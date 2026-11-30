from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional
import uuid
from django.db import transaction
from django.utils import timezone
from accounts.models import UserRole
from core.audit import record_audit_log
from core.scoping import resolve_scoped_branch_id
from .models import (
    Department,
    EquipmentMaintenanceLog,
    EquipmentStatus,
    MaintenanceStatus,
    MedicalEquipment,
    Vendor,
)

HOSPITAL_ADMIN_ROLES = {
    UserRole.SUPER_ADMIN,
    UserRole.HOSPITAL_OWNER,
    UserRole.HOSPITAL_ADMIN,
    UserRole.BRANCH_MANAGER,
    UserRole.INVENTORY_MANAGER,
}


def _q2(val: Decimal) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def can_manage_hospital_admin(user) -> bool:
    if not user or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False):
        return True
    return getattr(user, "role", None) in HOSPITAL_ADMIN_ROLES


@transaction.atomic
def create_department(
    *,
    tenant_id,
    name: str,
    code: Optional[str] = None,
    description: str = "",
    head_of_department=None,
    branch_id=None,
    actor=None,
    request=None,
) -> Department:
    if not tenant_id:
        raise ValueError("Tenant context is required.")
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Department name is required.")
    if head_of_department and getattr(head_of_department, "tenant_id", None) != tenant_id:
        raise ValueError("Department head must belong to the same organization.")

    scoped_branch = resolve_scoped_branch_id(
        tenant_id=tenant_id,
        requested_branch_id=branch_id,
    )
    clean_code = (code or "").strip().upper() or f"DEPT-{uuid.uuid4().hex[:5].upper()}"
    dept = Department.objects.create(
        tenant_id=tenant_id,
        branch_id=scoped_branch,
        name=clean_name,
        code=clean_code,
        description=(description or "").strip(),
        head_of_department=head_of_department,
        is_active=True,
    )
    record_audit_log(
        action="hospital.department.created",
        resource_type="Department",
        resource_id=dept.id,
        actor=actor,
        tenant_id=tenant_id,
        branch_id=scoped_branch,
        request=request,
        metadata={"code": dept.code, "name": dept.name},
    )
    return dept


@transaction.atomic
def create_vendor(
    *,
    tenant_id,
    name: str,
    code: Optional[str] = None,
    contact_person: str = "",
    phone_number: str = "",
    email: str = "",
    gstin: str = "",
    address: str = "",
    branch_id=None,
    actor=None,
    request=None,
) -> Vendor:
    if not tenant_id:
        raise ValueError("Tenant context is required.")
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Vendor name is required.")

    scoped_branch = resolve_scoped_branch_id(
        tenant_id=tenant_id,
        requested_branch_id=branch_id,
    )
    clean_code = (code or "").strip().upper() or f"VND-{uuid.uuid4().hex[:5].upper()}"
    vendor = Vendor.objects.create(
        tenant_id=tenant_id,
        branch_id=scoped_branch,
        name=clean_name,
        code=clean_code,
        contact_person=(contact_person or "").strip(),
        phone_number=(phone_number or "").strip(),
        email=(email or "").strip(),
        gstin=(gstin or "").strip().upper(),
        address=(address or "").strip(),
        is_active=True,
    )
    record_audit_log(
        action="hospital.vendor.created",
        resource_type="Vendor",
        resource_id=vendor.id,
        actor=actor,
        tenant_id=tenant_id,
        branch_id=scoped_branch,
        request=request,
        metadata={"code": vendor.code, "name": vendor.name},
    )
    return vendor


@transaction.atomic
def register_medical_equipment(
    *,
    tenant_id,
    name: str,
    asset_tag: Optional[str] = None,
    department: Optional[Department] = None,
    vendor: Optional[Vendor] = None,
    manufacturer: str = "",
    model_number: str = "",
    serial_number: str = "",
    purchase_date: Optional[date] = None,
    purchase_cost: Decimal = Decimal("0.00"),
    amc_provider: str = "",
    amc_expires_on: Optional[date] = None,
    branch_id=None,
    actor=None,
    request=None,
) -> MedicalEquipment:
    if not tenant_id:
        raise ValueError("Tenant context is required.")
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Equipment name is required.")
    cost_val = _q2(purchase_cost)
    if cost_val < Decimal("0.00"):
        raise ValueError("Purchase cost cannot be negative.")
    if department and department.tenant_id != tenant_id:
        raise ValueError("Department belongs to a different organization.")
    if vendor and vendor.tenant_id != tenant_id:
        raise ValueError("Vendor belongs to a different organization.")

    scoped_branch = resolve_scoped_branch_id(
        tenant_id=tenant_id,
        requested_branch_id=branch_id or (department.branch_id if department else None),
    )
    tag = (asset_tag or "").strip().upper() or f"EQP-{uuid.uuid4().hex[:6].upper()}"
    equip = MedicalEquipment.objects.create(
        tenant_id=tenant_id,
        branch_id=scoped_branch,
        name=clean_name,
        asset_tag=tag,
        department=department,
        vendor=vendor,
        manufacturer=(manufacturer or "").strip(),
        model_number=(model_number or "").strip(),
        serial_number=(serial_number or "").strip(),
        purchase_date=purchase_date,
        purchase_cost=cost_val,
        amc_provider=(amc_provider or "").strip(),
        amc_expires_on=amc_expires_on,
        status=EquipmentStatus.OPERATIONAL,
    )
    record_audit_log(
        action="hospital.equipment.registered",
        resource_type="MedicalEquipment",
        resource_id=equip.id,
        actor=actor,
        tenant_id=tenant_id,
        branch_id=scoped_branch,
        request=request,
        metadata={"asset_tag": equip.asset_tag, "name": equip.name},
    )
    return equip


@transaction.atomic
def schedule_or_complete_maintenance(
    *,
    tenant_id,
    equipment: MedicalEquipment,
    scheduled_date: Optional[date] = None,
    completed_date: Optional[date] = None,
    maintenance_type: str = "PREVENTIVE",
    cost: Decimal = Decimal("0.00"),
    notes: str = "",
    status: str = MaintenanceStatus.SCHEDULED,
    performed_by=None,
    request=None,
) -> EquipmentMaintenanceLog:
    if not tenant_id or equipment.tenant_id != tenant_id:
        raise ValueError("Equipment must belong to the active organization.")
    if status not in MaintenanceStatus.values:
        raise ValueError("Invalid maintenance status.")
    cost_val = _q2(cost)
    if cost_val < Decimal("0.00"):
        raise ValueError("Maintenance cost cannot be negative.")

    log = EquipmentMaintenanceLog.objects.create(
        tenant_id=tenant_id,
        branch_id=equipment.branch_id,
        equipment=equipment,
        scheduled_date=scheduled_date or timezone.localdate(),
        completed_date=completed_date or (timezone.localdate() if status == MaintenanceStatus.COMPLETED else None),
        maintenance_type=(maintenance_type or "PREVENTIVE").strip().upper(),
        cost=cost_val,
        notes=(notes or "").strip(),
        status=status,
        performed_by=performed_by,
    )

    if status == MaintenanceStatus.IN_PROGRESS and equipment.status != EquipmentStatus.OUT_OF_SERVICE:
        equipment.status = EquipmentStatus.UNDER_MAINTENANCE
        equipment.save(update_fields=["status", "updated_at"])
    elif status == MaintenanceStatus.COMPLETED and equipment.status == EquipmentStatus.UNDER_MAINTENANCE:
        equipment.status = EquipmentStatus.OPERATIONAL
        equipment.save(update_fields=["status", "updated_at"])

    record_audit_log(
        action="hospital.maintenance.logged",
        resource_type="EquipmentMaintenanceLog",
        resource_id=log.id,
        actor=performed_by,
        tenant_id=tenant_id,
        branch_id=equipment.branch_id,
        request=request,
        metadata={"equipment_id": str(equipment.id), "status": status, "cost": str(cost_val)},
    )
    return log

@transaction.atomic
def set_equipment_status(
    *,
    tenant_id,
    equipment_id,
    new_status: str,
    reason: str = "",
    actor=None,
    request=None,
) -> MedicalEquipment:
    equip = (
        MedicalEquipment.objects.select_for_update()
        .filter(id=equipment_id, tenant_id=tenant_id)
        .first()
    )
    if not equip:
        raise ValueError("Medical equipment not found in your organization.")

    normalized = (new_status or "").strip().upper()
    if normalized not in EquipmentStatus.values:
        raise ValueError("Invalid equipment status.")

    previous_status = equip.status
    equip.status = normalized
    equip.save(update_fields=["status", "updated_at"])

    record_audit_log(
        action="hospital.equipment.status_changed",
        resource_type="MedicalEquipment",
        resource_id=equip.id,
        actor=actor,
        tenant_id=tenant_id,
        branch_id=equip.branch_id,
        request=request,
        metadata={
            "asset_tag": equip.asset_tag,
            "previous_status": previous_status,
            "new_status": normalized,
            "reason": (reason or "").strip(),
        },
    )
    return equip


def list_amc_expiring_equipment(*, tenant_id, within_days: int = 30, branch_id=None):
    if not tenant_id:
        return MedicalEquipment.objects.none()
    cutoff = timezone.localdate() + timezone.timedelta(days=max(0, int(within_days)))
    qs = MedicalEquipment.objects.filter(
        tenant_id=tenant_id,
        amc_expires_on__isnull=False,
        amc_expires_on__lte=cutoff,
    ).exclude(status=EquipmentStatus.RETIRED)
    if branch_id:
        qs = qs.filter(branch_id=branch_id)
    return qs.order_by("amc_expires_on", "asset_tag")