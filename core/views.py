import os

from django.contrib import messages as flash
from django.contrib.auth import login, logout
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, SetPasswordForm
from django.core.exceptions import PermissionDenied
from django.utils.http import url_has_allowed_host_and_scheme
from django.conf import settings
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from blp_engine import policy as blp

from .access import current_subject
from .forms import AdminCreateUserForm, RegisterForm
from .models import AuditLog, Compartment, Document, Report, Subject

NEXT_OK = {"/", "/messages/", "/audit/", "/simulator/", "/manage/"}


# ---------- helpers ----------
def _me(request):
    s = current_subject(request)
    if s is None:
        raise Http404("Ma'lumotlar yo'q: `python manage.py seed_data` buyrug'ini bajaring.")
    return s


def _log(me, action, target, d):
    AuditLog.objects.create(
        subject=me, subject_name=me.name, action=action, target=target[:200],
        allowed=d.allowed, rule=d.rule, explanation=d.explanation,
    )


def _block(request, d):
    flash.error(request, f"BLP BLOKI · {d.rule}. {d.explanation}")


def _post_label(request, level_key="level", comps_key="compartments"):
    """Build (Label, Compartment queryset) from POST data, or (None, empty)."""
    try:
        level = int(request.POST.get(level_key, ""))
    except ValueError:
        return None, Compartment.objects.none()
    if level not in blp.LEVELS:
        return None, Compartment.objects.none()
    comps = Compartment.objects.filter(name__in=request.POST.getlist(comps_key))
    return blp.Label(level, frozenset(c.name for c in comps)), comps


# ---------- profile switcher ----------
@require_POST
def switch_subject(request):
    if not request.user.is_staff:
        raise PermissionDenied
    sid = request.POST.get("subject_id", "")
    if sid.isdigit() and Subject.objects.filter(pk=sid, status="APPROVED").exists():
        request.session["subject_id"] = int(sid)
    nxt = request.POST.get("next", "/")
    return redirect(nxt if nxt in NEXT_OK else "/")


# ---------- documents ----------
def document_list(request):
    _me(request)
    docs = Document.objects.select_related("author").prefetch_related("compartments").order_by("level", "id")
    return render(request, "core/documents.html", {"docs": docs})


def document_read(request, pk):
    me = _me(request)
    doc = get_object_or_404(Document.objects.prefetch_related("compartments"), pk=pk)
    d = blp.check_read(me.label, doc.label)
    _log(me, blp.READ, doc.title, d)
    if not d.allowed:
        _block(request, d)
        return redirect("document_list")
    return render(request, "core/document_read.html", {"doc": doc, "decision": d})


def document_download(request, pk):
    me = _me(request)
    doc = get_object_or_404(Document, pk=pk)
    if not doc.file:
        raise Http404("Faylga ega emas.")
    d = blp.check_read(me.label, doc.label)
    _log(me, blp.READ, f"{doc.title} (fayl)", d)
    if not d.allowed:
        _block(request, d)
        return redirect("document_list")
    try:
        fh = doc.file.open("rb")
    except FileNotFoundError:
        raise Http404("Fayl topilmadi.")
    return FileResponse(fh, as_attachment=True, filename=doc.original_name or os.path.basename(doc.file.name))


def document_edit(request, pk):
    me = _me(request)
    doc = get_object_or_404(Document.objects.prefetch_related("compartments"), pk=pk)
    d = blp.check_write(me.label, doc.label)
    if request.method == "POST":
        text = request.POST.get("text", "").strip()
        if not text:
            flash.warning(request, "Qo‘shiladigan matn bo‘sh.")
            return redirect("document_edit", pk=pk)
        _log(me, blp.WRITE, doc.title, d)
        if d.allowed:
            stamp = timezone.localtime().strftime("%d.%m.%Y %H:%M")
            doc.content += f"\n[{stamp}] {me.name}: {text}"
            doc.save()
            flash.success(request, "Yozuv hujjatga qo‘shildi. " + d.explanation)
        else:
            _block(request, d)
        return redirect("document_list")
    if not d.allowed:
        _log(me, blp.WRITE, doc.title, d)
        _block(request, d)
        return redirect("document_list")
    can_read = blp.check_read(me.label, doc.label).allowed
    return render(request, "core/document_edit.html", {"doc": doc, "decision": d, "can_read": can_read})


@require_POST
def document_create(request):
    me = _me(request)
    title = request.POST.get("title", "").strip()
    content = request.POST.get("content", "").strip()
    upload = request.FILES.get("file")
    target, comps = _post_label(request)
    if not title or (not content and not upload) or target is None:
        flash.warning(request, "Sarlavha, daraja va mazmun yoki fayl to‘ldirilishi shart.")
        return redirect("document_list")
    if upload:
        ext = os.path.splitext(upload.name)[1].lower()
        if ext not in settings.ALLOWED_UPLOAD_EXTS:
            flash.warning(request, "Fayl turi ruxsat etilmagan. Ruxsat: " + ", ".join(sorted(settings.ALLOWED_UPLOAD_EXTS)))
            return redirect("document_list")
        if upload.size > settings.MAX_UPLOAD_MB * 1024 * 1024:
            flash.warning(request, f"Fayl hajmi {settings.MAX_UPLOAD_MB} MB dan oshmasligi kerak.")
            return redirect("document_list")
    d = blp.check_write(me.label, target)
    _log(me, blp.CREATE, title, d)
    if d.allowed:
        doc = Document.objects.create(title=title, content=content, level=target.level, author=me,
                                      file=upload or "", original_name=(os.path.basename(upload.name)[:255] if upload else ""))
        doc.compartments.set(comps)
        flash.success(request, f"Hujjat yaratildi: «{title}». " + d.explanation)
    else:
        _block(request, d)
    return redirect("document_list")


def document_declassify(request, pk):
    me = _me(request)
    doc = get_object_or_404(Document.objects.prefetch_related("compartments"), pk=pk)
    lines = doc.content.splitlines()
    if request.method == "POST":
        try:
            new_level = int(request.POST.get("level", ""))
        except ValueError:
            new_level = doc.level
        redact = {int(i) for i in request.POST.getlist("redact") if i.isdigit()}
        if doc.file and not request.POST.get("drop_file"):
            flash.warning(request, "Ilova fayl tahrirlanmaydi: deklassifikatsiya uchun faylni o‘chirishni tasdiqlang.")
            return redirect("document_declassify", pk=pk)
        d = blp.check_declassify(me.label, doc.label, new_level, me.is_trusted_officer)
        _log(me, blp.DECLASSIFY, f"{doc.title} → {blp.LEVELS.get(new_level, ('?', '?'))[1]}", d)
        if d.allowed:
            doc.content = "\n".join("[███ TAHRIRLANDI ███]" if i in redact else t for i, t in enumerate(lines))
            doc.level = new_level
            if doc.file:
                doc.file.delete(save=False)
                doc.file, doc.original_name = "", ""
            doc.save()
            flash.success(request, f"Deklassifikatsiya bajarildi. {len(redact)} ta qator tahrirlandi. " + d.explanation)
        else:
            _block(request, d)
        return redirect("document_list")
    if doc.level == 0:
        flash.warning(request, "Ochiq hujjatni deklassifikatsiya qilib bo‘lmaydi.")
        return redirect("document_list")
    d = blp.check_declassify(me.label, doc.label, doc.level - 1, me.is_trusted_officer)
    if not d.allowed:
        _log(me, blp.DECLASSIFY, doc.title, d)
        _block(request, d)
        return redirect("document_list")
    lower = [(k, blp.LEVELS[k][1]) for k in range(doc.level)]
    return render(request, "core/document_declassify.html",
                  {"doc": doc, "decision": d, "lines": list(enumerate(lines)), "lower": lower})


# ---------- reports / orders ----------
def report_list(request):
    me = _me(request)
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        body = request.POST.get("body", "").strip()
        kind = request.POST.get("kind", "RAPORT")
        if kind not in dict(Report.KINDS):
            kind = "RAPORT"
        upload = request.FILES.get("file")
        target, comps = _post_label(request)
        if not title or (not body and not upload) or target is None:
            flash.warning(request, "Mavzu, daraja va matn yoki fayl to‘ldirilishi shart.")
            return redirect("report_list")
        if upload:
            ext = os.path.splitext(upload.name)[1].lower()
            if ext not in settings.ALLOWED_UPLOAD_EXTS:
                flash.warning(request, "Fayl turi ruxsat etilmagan. Ruxsat: " + ", ".join(sorted(settings.ALLOWED_UPLOAD_EXTS)))
                return redirect("report_list")
            if upload.size > settings.MAX_UPLOAD_MB * 1024 * 1024:
                flash.warning(request, f"Fayl hajmi {settings.MAX_UPLOAD_MB} MB dan oshmasligi kerak.")
                return redirect("report_list")
        d = blp.check_write(me.label, target)
        _log(me, blp.SEND, f"{dict(Report.KINDS)[kind]}: {title}", d)
        if d.allowed:
            r = Report.objects.create(author=me, kind=kind, title=title, body=body, level=target.level,
                                      file=upload or "", original_name=(os.path.basename(upload.name)[:255] if upload else ""))
            r.compartments.set(comps)
            flash.success(request, "Xabar yuborildi (yuqoriga yozish). " + d.explanation)
        else:
            _block(request, d)
        return redirect("report_list")
    inbox, sent = [], []
    for r in Report.objects.select_related("author").prefetch_related("compartments"):
        r.can_read = blp.check_read(me.label, r.label).allowed
        if r.can_read:
            inbox.append(r)
        if r.author_id == me.id:
            sent.append(r)
    return render(request, "core/reports.html", {"inbox": inbox, "sent": sent})


def report_download(request, pk):
    me = _me(request)
    r = get_object_or_404(Report, pk=pk)
    if not r.file:
        raise Http404("Faylga ega emas.")
    d = blp.check_read(me.label, r.label)
    _log(me, blp.READ, f"{r.title} (fayl)", d)
    if not d.allowed:
        _block(request, d)
        return redirect("report_list")
    try:
        fh = r.file.open("rb")
    except FileNotFoundError:
        raise Http404("Fayl topilmadi.")
    return FileResponse(fh, as_attachment=True, filename=r.original_name or os.path.basename(r.file.name))


# ---------- audit ----------
def audit_log(request):
    _me(request)
    logs = AuditLog.objects.all()[:200]
    return render(request, "core/audit.html", {
        "logs": logs,
        "n_ok": AuditLog.objects.filter(allowed=True).count(),
        "n_no": AuditLog.objects.filter(allowed=False).count(),
        "live": "live" in request.GET,
    })


# ---------- simulator ----------
def simulator(request):
    _me(request)
    docs = Document.objects.prefetch_related("compartments").order_by("level", "id")
    ctx = {"docs": docs, "form": {}, "actions": [blp.READ, blp.WRITE, blp.CREATE, blp.SEND]}
    if request.method == "POST":
        subj = get_object_or_404(Subject.objects.prefetch_related("compartments"), pk=request.POST.get("subject"))
        action = request.POST.get("action", blp.READ)
        if action not in ctx["actions"]:
            action = blp.READ
        obj_key = request.POST.get("object", "custom")
        if obj_key == "custom":
            obj_label, _ = _post_label(request, "c_level", "c_comps")
            obj_label = obj_label or blp.Label(0)
            obj_name = "Maxsus ob'ekt"
        else:
            doc = get_object_or_404(Document.objects.prefetch_related("compartments"), pk=obj_key)
            obj_label, obj_name = doc.label, doc.title
        result = blp.evaluate(action, subj.label, obj_label)
        ctx.update(result=result, action=action, subj=subj, obj_name=obj_name,
                   subj_txt=blp.describe(subj.label), obj_txt=blp.describe(obj_label))
        ctx["form"] = {"subject": request.POST.get("subject"), "object": obj_key, "action": action,
                       "c_level": request.POST.get("c_level", "0"), "c_comps": request.POST.getlist("c_comps")}
    return render(request, "core/simulator.html", ctx)


# ---------- auth / registration / admin approval ----------
def login_view(request):
    nxt = request.POST.get("next") or request.GET.get("next") or "/"
    if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        nxt = "/"
    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        return redirect(nxt)
    return render(request, "core/login.html", {"form": form, "next": nxt})


def register_view(request):
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        Subject.objects.create(user=user, name=form.cleaned_data["full_name"],
                               rank=form.cleaned_data["rank"], level=0, status="PENDING")
        flash.success(request, "Ariza yuborildi. Administrator tasdiqlagach tizimga kira olasiz.")
        return redirect("login")
    return render(request, "core/register.html", {"form": form})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("login")


def pending_view(request):
    sub = Subject.objects.filter(user=request.user).first()
    if request.user.is_staff or (sub and sub.status == "APPROVED"):
        return redirect("document_list")
    return render(request, "core/pending.html", {"sub": sub})


def manage_users(request):
    if not request.user.is_staff:
        raise PermissionDenied
    rows = list(Subject.objects.filter(user__isnull=False).select_related("user").prefetch_related("compartments"))
    for s in rows:
        s.comp_names = {c.name for c in s.compartments.all()}
    groups = [
        ("Kutilayotgan arizalar", [s for s in rows if s.status == "PENDING"]),
        ("Tasdiqlangan foydalanuvchilar", [s for s in rows if s.status == "APPROVED"]),
        ("Rad etilgan / bloklangan", [s for s in rows if s.status == "REJECTED"]),
    ]
    return render(request, "core/manage.html", {"groups": groups})


@require_POST
def manage_decide(request, pk):
    if not request.user.is_staff:
        raise PermissionDenied
    s = get_object_or_404(Subject, pk=pk, user__isnull=False)
    decision = request.POST.get("decision")
    if decision == "approve":
        target, comps = _post_label(request)
        if target is None:
            flash.warning(request, "Daraja noto‘g‘ri.")
            return redirect("manage_users")
        s.level, s.status = target.level, "APPROVED"
        s.is_trusted_officer = "trusted" in request.POST
        s.save()
        s.compartments.set(comps)
        action, text = "APPROVE", f"{s.name}: {blp.LEVELS[s.level][1]}, bo'limlar: {', '.join(sorted(target.compartments)) or '—'}"
        flash.success(request, f"{s.name} tasdiqlandi.")
    elif decision == "reject":
        s.status = "REJECTED"
        s.save()
        action, text = "REJECT", f"{s.name} rad etildi / bloklandi"
        flash.warning(request, f"{s.name} rad etildi.")
    else:
        return redirect("manage_users")
    AuditLog.objects.create(subject=None, subject_name=request.user.username, action=action, target=s.name[:200],
                            allowed=True, rule="Administrator nazorati (kirish tasdiqlash)", explanation=text)
    return redirect("manage_users")


def _admin_log(request, action, target, text):
    AuditLog.objects.create(subject=None, subject_name=request.user.username, action=action,
                            target=target[:200], allowed=True,
                            rule="Administrator nazorati (foydalanuvchilar)", explanation=text)


def manage_create(request):
    if not request.user.is_staff:
        raise PermissionDenied
    form = AdminCreateUserForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        s = user.subject
        _admin_log(request, "CREATE_USER", s.name,
                   f"{s.name} ({user.username}) administrator tomonidan yaratildi: {blp.LEVELS[s.level][1]}")
        flash.success(request, f"{s.name} yaratildi va tasdiqlandi.")
        return redirect("manage_users")
    return render(request, "core/manage_create.html", {"form": form})


def manage_password(request, pk):
    if not request.user.is_staff:
        raise PermissionDenied
    s = get_object_or_404(Subject, pk=pk, user__isnull=False)
    form = SetPasswordForm(s.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        _admin_log(request, "RESET_PASSWORD", s.name, f"{s.name} ({s.user.username}) paroli tiklandi")
        flash.success(request, f"{s.name} uchun yangi parol o‘rnatildi.")
        return redirect("manage_users")
    return render(request, "core/manage_password.html", {"form": form, "sub": s})


@require_POST
def manage_delete(request, pk):
    if not request.user.is_staff:
        raise PermissionDenied
    s = get_object_or_404(Subject, pk=pk, user__isnull=False)
    user = s.user
    if user.pk == request.user.pk:
        flash.warning(request, "O‘zingizni o‘chira olmaysiz.")
        return redirect("manage_users")
    if user.is_superuser:
        flash.warning(request, "Superuserni bu yerdan o‘chirib bo‘lmaydi.")
        return redirect("manage_users")
    name, username = s.name, user.username
    user.delete()  # Subject (va uning raportlari) CASCADE bilan o‘chadi
    _admin_log(request, "DELETE_USER", name, f"{name} ({username}) o‘chirildi")
    flash.success(request, f"{name} o‘chirildi.")
    return redirect("manage_users")
