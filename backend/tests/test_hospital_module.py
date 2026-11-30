from datetime import date
from decimal import Decimal
import pytest
from accounts.models import User, UserRole
from hospital.models import EquipmentStatus, MaintenanceStatus
from hospital.services import (
    create_department,
    create_vendor,
    register_medical_equipment,
    schedule_or_complete_maintenance,
)
from tenants.services import provision_tenant


@pytest.mark.django_db
def test_hospital_department_vendor_equipment_and_maintenance_flow():
    tenant = provision_tenant(name="Metro Care Hospital", slug="metro-care-hospital")
    admin = User.objects.create_user(
        username="hosp_admin",
        password="StrongPassword123!",
        role=UserRole.HOSPITAL_ADMIN,
        tenant_id=tenant.id,
    )

    dept = create_department(tenant_id=tenant.id, name="Cardiology", code="CARD", actor=admin)
    vendor = create_vendor(
        tenant_id=tenant.id,
        name="MedTech India Pvt Ltd",
        code="VND-MT",
        gstin="09AABCM1234F1Z5",
        actor=admin,
    )
    equip = register_medical_equipment(
        tenant_id=tenant.id,
        name="12-Channel ECG Machine",
        asset_tag="ECG-001",
        department=dept,
        vendor=vendor,
        purchase_cost=Decimal("185000.00"),
        amc_expires_on=date(2027, 11, 30),
        actor=admin,
    )
    assert equip.status == EquipmentStatus.OPERATIONAL

    log = schedule_or_complete_maintenance(
        tenant_id=tenant.id,
        equipment=equip,
        scheduled_date=date(2026, 12, 10),
        cost=Decimal("4500.00"),
        notes="Quarterly calibration",
        status=MaintenanceStatus.IN_PROGRESS,
        performed_by=admin,
    )
    equip.refresh_from_db()
    assert log.status == MaintenanceStatus.IN_PROGRESS
    assert equip.status == EquipmentStatus.UNDER_MAINTENANCE

    schedule_or_complete_maintenance(
        tenant_id=tenant.id,
        equipment=equip,
        completed_date=date(2026, 12, 10),
        cost=Decimal("0.00"),
        status=MaintenanceStatus.COMPLETED,
        performed_by=admin,
    )
    equip.refresh_from_db()
    assert equip.status == EquipmentStatus.OPERATIONAL


@pytest.mark.django_db
def test_hospital_cross_tenant_equipment_rejected():
    tenant_a = provision_tenant(name="Hospital One", slug="hospital-one")
    tenant_b = provision_tenant(name="Hospital Two", slug="hospital-two")
    dept_a = create_department(tenant_id=tenant_a.id, name="Radiology", code="RAD")

    with pytest.raises(ValueError, match="different organization"):
        register_medical_equipment(
            tenant_id=tenant_b.id,
            name="Portable X-Ray",
            asset_tag="XRAY-9",
            department=dept_a,
        )

@pytest.mark.django_db
def test_hospital_equipment_status_transition_and_amc_expiry_filter():
    from datetime import timedelta
    from django.utils import timezone
    from hospital.services import list_amc_expiring_equipment, set_equipment_status

    tenant = provision_tenant(name="AMC Test Hospital", slug="amc-test-hospital")
    admin = User.objects.create_user(
        username="amc_admin",
        password="StrongPassword123!",
        role=UserRole.HOSPITAL_ADMIN,
        tenant_id=tenant.id,
    )
    today = timezone.localdate()
    soon_equip = register_medical_equipment(
        tenant_id=tenant.id,
        name="Infusion Pump",
        asset_tag="INF-01",
        amc_expires_on=today + timedelta(days=15),
        actor=admin,
    )
    later_equip = register_medical_equipment(
        tenant_id=tenant.id,
        name="MRI Scanner",
        asset_tag="MRI-01",
        amc_expires_on=today + timedelta(days=180),
        actor=admin,
    )

    expiring = list(list_amc_expiring_equipment(tenant_id=tenant.id, within_days=30))
    assert [e.id for e in expiring] == [soon_equip.id]

    updated = set_equipment_status(
        tenant_id=tenant.id,
        equipment_id=later_equip.id,
        new_status=EquipmentStatus.OUT_OF_SERVICE,
        reason="Magnet quench inspection",
        actor=admin,
    )
    assert updated.status == EquipmentStatus.OUT_OF_SERVICE