# backend/integrations/views.py
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from .services import get_integrations_status


@login_required
def integrations_status_view(request):
    tenant_id = (
        getattr(request, "active_tenant_id", None)
        or getattr(request.user, "tenant_id", None)
    )
    return JsonResponse(get_integrations_status(tenant_id=tenant_id))