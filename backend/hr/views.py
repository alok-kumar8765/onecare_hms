
from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render, redirect

from tenants.models import ModuleCode
from tenants.services import is_module_enabled

from .models import (
    AttendanceRecord,
    AttendanceStatus,
    DutyRoster,
    LeaveRequest,
    LeaveType,
    PayrollRun,
    ShiftTemplate,
    StaffProfile,
)

from .services import (
    assign_duty_roster,
    can_manage_hr,
    create_or_update_staff_profile,
    create_shift_template,
    finalize_payroll_run,
    generate_payroll_run,
    mark_payroll_run_paid,
    record_attendance,
    review_leave_request,
    submit_leave_request,
)

User = get_user_model()


@login_required
def hr_dashboard_view(request):

    tenant_id = (
        getattr(request, "active_tenant_id", None)
        or getattr(request.user, "tenant_id", None)
    )

    if not tenant_id:
        return render(
            request,
            "hr/dashboard.html",
            {"error": "No tenant context found."},
        )

    if not is_module_enabled(tenant_id, ModuleCode.HR):
        return render(
            request,
            "clinic/module_disabled.html",
            {"module_name": "HR & Staff Management"},
        )

    feedback = None
    error = None

    # Handle POST actions
    if request.method == "POST":

        action = request.POST.get("action")

        try:

            if action == "finalize_payroll":

                if not can_manage_hr(request.user):
                    raise ValueError(
                        "You do not have permission to finalize payroll."
                    )

                run = finalize_payroll_run(
                    tenant_id=tenant_id,
                    payroll_run_id=request.POST.get("payroll_run_id"),
                    actor=request.user,
                    request=request,
                )

                feedback = (
                    f"Finalized payroll for "
                    f"{run.period_month}/{run.period_year}."
                )

            elif action == "mark_payroll_paid":

                if not can_manage_hr(request.user):
                    raise ValueError(
                        "You do not have permission to mark payroll as paid."
                    )

                run = mark_payroll_run_paid(
                    tenant_id=tenant_id,
                    payroll_run_id=request.POST.get("payroll_run_id"),
                    actor=request.user,
                    request=request,
                )

                feedback = (
                    f"Marked payroll "
                    f"{run.period_month}/{run.period_year} as PAID."
                )

        except ValueError as exc:
            error = str(exc)

    context = {
        "staff_profiles": StaffProfile.objects.filter(
            tenant_id=tenant_id
        ).select_related("user")[:50],

        "shifts": ShiftTemplate.objects.filter(
            tenant_id=tenant_id
        )[:30],

        "rosters": DutyRoster.objects.filter(
            tenant_id=tenant_id
        ).select_related("staff", "shift")[:40],

        "attendance_records": AttendanceRecord.objects.filter(
            tenant_id=tenant_id
        ).select_related("staff")[:40],

        "leave_requests": LeaveRequest.objects.filter(
            tenant_id=tenant_id
        ).select_related("staff")[:40],

        "payroll_runs": PayrollRun.objects.filter(
            tenant_id=tenant_id
        )[:24],

        "tenant_users": User.objects.filter(
            tenant_id=tenant_id
        ).order_by("username")[:50],

        "leave_types": LeaveType.choices,
        "attendance_statuses": AttendanceStatus.choices,

        "can_manage_hr": can_manage_hr(request.user),

        "feedback": feedback,
        "error": error,
    }

    return render(
        request,
        "hr/dashboard.html",
        context,
    )


@login_required
def hr_health_view(request):

    tenant_id = (
        getattr(request, "active_tenant_id", None)
        or getattr(request.user, "tenant_id", None)
    )

    if not tenant_id:
        return JsonResponse(
            {"detail": "No tenant context found."},
            status=403,
        )

    return JsonResponse({
        "status": "ok",
        "module": "hr",
        "tenant_id": str(tenant_id),
    })
