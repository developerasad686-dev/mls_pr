from blp_engine.policy import LEVELS

from .access import current_subject
from .models import Compartment, Subject


def mls(request):
    ctx = {
        "subjects": list(Subject.objects.filter(status="APPROVED").prefetch_related("compartments")),
        "me": current_subject(request),
        "all_compartments": Compartment.objects.all(),
        "levels": [(k, v[1]) for k, v in LEVELS.items()],
    }
    u = request.user
    if u.is_authenticated and u.is_staff:
        ctx["pending_count"] = Subject.objects.filter(status="PENDING").count()
    return ctx
