from django.http import HttpResponseForbidden
from django.shortcuts import redirect

from .models import Subject

OPEN_PATHS = {"/login/", "/register/", "/logout/"}


class ApprovalMiddleware:
    """Login required everywhere; non-admin users need admin approval."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        if path in OPEN_PATHS:
            return self.get_response(request)
        user = request.user
        if not user.is_authenticated:
            return redirect(f"/login/?next={path}")
        if not user.is_staff:
            if path.startswith("/manage/"):
                return HttpResponseForbidden("Ruxsat yo'q: faqat administrator.")
            approved = Subject.objects.filter(user=user, status="APPROVED").exists()
            if not approved and path != "/pending/":
                return redirect("/pending/")
        return self.get_response(request)
