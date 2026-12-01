from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from .services import build_tenant_analytics_summary


@login_required
def analytics_dashboard_view(request):
    tenant_id = (
        getattr(request, "active_tenant_id", None)
        or getattr(request.user, "tenant_id", None)
    )
    branch_id = getattr(request, "active_branch_id", None)
    if not tenant_id:
        return render(
            request,
            "analytics/dashboard.html",
            {"summary": None, "error": "No tenant organization linked to your account."},
        )

    summary = build_tenant_analytics_summary(tenant_id=tenant_id, branch_id=branch_id)
    if request.GET.get("format") == "json":
        return JsonResponse(summary)
    return render(request, "analytics/dashboard.html", {"summary": summary, "error": None})