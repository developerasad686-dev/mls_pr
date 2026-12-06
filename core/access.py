from .models import Subject


def current_subject(request):
    """Active BLP subject. Regular users: their own approved profile.
    Admins (is_staff): the demo profile chosen in the top-bar switcher."""
    u = request.user
    if not u.is_authenticated:
        return None
    if u.is_staff:
        sid = request.session.get("subject_id")
        s = Subject.objects.filter(pk=sid, status="APPROVED").first() if sid else None
        return s or Subject.objects.filter(status="APPROVED").first()
    return Subject.objects.filter(user=u, status="APPROVED").first()
