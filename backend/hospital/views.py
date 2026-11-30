
# backend/hospital/views.py

from datetime import date
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render

from .models import (
    Department,
    EquipmentMaintenanceLog,
    MaintenanceStatus,
    MedicalEquipment,
    Vendor,
)

from .services import (
    can_manage_hospital_admin,
    create_department,
    create_vendor,
    list_amc_expiring_equipment,
    register_medical_equipment,
    schedule_or_complete_maintenance,
    set_equipment_status,
)


def _parse_date(raw):
    if not raw:
        return None

    try:
        return date.fromisoformat(str(raw).strip())
    except ValueError:
        return None


@login_required
def hospital_admin_view(request):

    tenant_id = (
        getattr(request, "active_tenant_id", None)
        or getattr(request.user, "tenant_id", None)
    )

    if not tenant_id:
        return render(
            request,
            "hospital/dashboard.html",
            {
                "error": "No tenant context found.",
                "departments": [],
                "amc_expiring_equipment": [],
            },
        )

    feedback = None
    error = None

    # Handle POST actions
    if request.method == "POST":

        action = request.POST.get("action")

        try:

            if not can_manage_hospital_admin(request.user):
                raise ValueError(
                    "You do not have permission to modify hospital administration records."
                )

            if action == "create_department":

                dept = create_department(
                    tenant_id=tenant_id,
                    name=request.POST.get("name") or "",
                    code=request.POST.get("code") or None,
                    description=request.POST.get("description") or "",
                    branch_id=(
                        request.POST.get("branch_id")
                        or getattr(request.user, "primary_branch_id", None)
                    ),
                    actor=request.user,
                    request=request,
                )

                feedback = (
                    f"Created department {dept.code} - {dept.name}."
                )

            elif action == "create_vendor":

                vendor = create_vendor(
                    tenant_id=tenant_id,
                    name=request.POST.get("name") or "",
                    code=request.POST.get("code") or None,
                    contact_person=request.POST.get("contact_person") or "",
                    phone_number=request.POST.get("phone_number") or "",
                    gstin=request.POST.get("gstin") or "",
                    branch_id=(
                        request.POST.get("branch_id")
                        or getattr(request.user, "primary_branch_id", None)
                    ),
                    actor=request.user,
                    request=request,
                )

                feedback = (
                    f"Registered vendor {vendor.code} - {vendor.name}."
                )

            elif action == "register_equipment":

                dept = (
                    Department.objects.filter(
                        id=request.POST.get("department_id"),
                        tenant_id=tenant_id,
                    ).first()
                    if request.POST.get("department_id")
                    else None
                )

                vendor = (
                    Vendor.objects.filter(
                        id=request.POST.get("vendor_id"),
                        tenant_id=tenant_id,
                    ).first()
                    if request.POST.get("vendor_id")
                    else None
                )

                equip = register_medical_equipment(
                    tenant_id=tenant_id,
                    name=request.POST.get("name") or "",
                    asset_tag=request.POST.get("asset_tag") or None,
                    department=dept,
                    vendor=vendor,
                    purchase_cost=Decimal(
                        request.POST.get("purchase_cost") or "0.00"
                    ),
                    amc_provider=request.POST.get("amc_provider") or "",
                    amc_expires_on=_parse_date(
                        request.POST.get("amc_expires_on")
                    ),
                    branch_id=(
                        request.POST.get("branch_id")
                        or getattr(request.user, "primary_branch_id", None)
                    ),
                    actor=request.user,
                    request=request,
                )

                feedback = (
                    f"Registered equipment {equip.asset_tag} - {equip.name}."
                )

            elif action == "log_maintenance":

                equip = MedicalEquipment.objects.filter(
                    id=request.POST.get("equipment_id"),
                    tenant_id=tenant_id,
                ).first()

                if not equip:
                    raise ValueError(
                        "Select valid equipment in your organization."
                    )

                schedule_or_complete_maintenance(
                    tenant_id=tenant_id,
                    equipment=equip,
                    scheduled_date=(
                        _parse_date(request.POST.get("scheduled_date"))
                        or date.today()
                    ),
                    completed_date=_parse_date(
                        request.POST.get("completed_date")
                    ),
                    maintenance_type=(
                        request.POST.get("maintenance_type")
                        or "PREVENTIVE"
                    ),
                    cost=Decimal(
                        request.POST.get("cost") or "0.00"
                    ),
                    notes=request.POST.get("notes") or "",
                    status=(
                        request.POST.get("status")
                        or MaintenanceStatus.SCHEDULED
                    ),
                    performed_by=request.user,
                    request=request,
                )

                feedback = (
                    f"Logged maintenance entry for {equip.asset_tag}."
                )

            elif action == "set_equipment_status":

                equip = set_equipment_status(
                    tenant_id=tenant_id,
                    equipment_id=request.POST.get("equipment_id"),
                    new_status=request.POST.get("status") or "",
                    reason=request.POST.get("reason") or "",
                    actor=request.user,
                    request=request,
                )

                feedback = (
                    f"Updated {equip.asset_tag} status to {equip.status}."
                )

        except (ValueError, TypeError) as exc:
            error = str(exc)

    # Dashboard data
    departments = Department.objects.filter(
        tenant_id=tenant_id
    )[:40]

    vendors = Vendor.objects.filter(
        tenant_id=tenant_id
    )[:40]

    equipment_list = MedicalEquipment.objects.filter(
        tenant_id=tenant_id
    ).select_related(
        "department",
        "vendor",
    )[:50]

    maintenance_logs = EquipmentMaintenanceLog.objects.filter(
        tenant_id=tenant_id
    ).select_related(
        "equipment",
    )[:40]

    # AMC expiry alerts - next 30 days
    amc_expiring_equipment = list_amc_expiring_equipment(
        tenant_id=tenant_id,
        within_days=30,
    )[:20]

    return render(
        request,
        "hospital/dashboard.html",
        {
            "departments": departments,
            "vendors": vendors,
            "equipment_list": equipment_list,
            "maintenance_logs": maintenance_logs,
            "maintenance_statuses": MaintenanceStatus.choices,
            "amc_expiring_equipment": amc_expiring_equipment,
            "feedback": feedback,
            "error": error,
        },
    )


@login_required
def hospital_health_view(request):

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
        "module": "hospital",
        "tenant_id": str(tenant_id),
    })
