import uuid
from decimal import Decimal
import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from clinic.models import Patient
from ipd.models import IPDAdmission
from ipd.services import admit_patient_to_bed, create_ward_with_beds, discharge_ipd_patient
from tenants.models import Branch, ModuleCode, ModuleEntitlement, SubscriptionPlan, Tenant

User = get_user_model()


def _setup_tenant_and_user(*, slug: str, role: str = "HOSPITAL_ADMIN", username: str = None):
    plan, _ = SubscriptionPlan.objects.get_or_create(
        code="PLAN-TEST",
        defaults={"name": "Test Plan", "max_branches": 5, "default_modules": ["IPD", "ANALYTICS"]},
    )
    tenant = Tenant.objects.create(
        name=f"Hospital {slug}",
        slug=slug,
        plan=plan,
        is_active=True,
    )
    branch = Branch.objects.create(
        tenant=tenant,
        name=f"{slug} Main",
        code="MAIN",
        is_main=True,
        is_active=True,
    )
    for mod in (ModuleCode.IPD, ModuleCode.CLINIC_OPD, ModuleCode.ANALYTICS):
        ModuleEntitlement.objects.get_or_create(
            tenant=tenant,
            module_code=mod,
            defaults={"is_enabled": True},
        )
    user = User.objects.create_user(
        username=username or f"user_{slug}_{uuid.uuid4().hex[:6]}",
        password="TestPassword@123",
        tenant_id=tenant.id,
        primary_branch_id=branch.id,
        role=role,
    )
    return tenant, branch, user


@pytest.mark.django_db
def test_ipd_discharge_report_json_and_cross_tenant_isolation(client):
    tenant_a, branch_a, admin_a = _setup_tenant_and_user(slug="hosp-a-disc")
    tenant_b, _, admin_b = _setup_tenant_and_user(slug="hosp-b-disc")

    ward, beds = create_ward_with_beds(
        tenant_id=tenant_a.id,
        code="GW-1",
        name="General Ward",
        daily_charge=Decimal("1200.00"),
        bed_count=1,
        branch_id=branch_a.id,
        actor=admin_a,
    )
    patient = Patient.objects.create(
        tenant_id=tenant_a.id,
        branch_id=branch_a.id,
        uhid=f"UHID-{uuid.uuid4().hex[:6]}",
        full_name="Ramesh Verma",
        allergies_notes="Penicillin",
    )
    admission = admit_patient_to_bed(
        tenant_id=tenant_a.id,
        patient=patient,
        bed_id=beds[0].id,
        admission_reason="Viral fever observation",
        admitting_doctor=admin_a,
        branch_id=branch_a.id,
        actor=admin_a,
    )
    discharge_ipd_patient(
        tenant_id=tenant_a.id,
        admission_id=admission.id,
        discharge_summary="Recovered and afebrile.",
        actor=admin_a,
    )

    url = reverse("ipd-discharge-report", kwargs={"admission_id": admission.id})

    client.force_login(admin_a)
    res_json = client.get(f"{url}?format=json")
    assert res_json.status_code == 200
    payload = res_json.json()
    assert payload["admission_number"] == admission.admission_number
    assert payload["bed_released"] is True

    client.force_login(admin_b)
    res_cross = client.get(f"{url}?format=json")
    assert res_cross.status_code in (400, 403, 404)


@pytest.mark.django_db
def test_doctor_consolidated_patient_report_role_and_tenant_guard(client):
    tenant_a, branch_a, doctor_a = _setup_tenant_and_user(slug="hosp-a-doc", role="DOCTOR")
    tenant_b, _, doctor_b = _setup_tenant_and_user(slug="hosp-b-doc", role="DOCTOR")
    _, _, receptionist = _setup_tenant_and_user(slug="hosp-a-rec", role="RECEPTIONIST")

    patient = Patient.objects.create(
        tenant_id=tenant_a.id,
        branch_id=branch_a.id,
        uhid=f"UHID-{uuid.uuid4().hex[:6]}",
        full_name="Sunita Nair",
        allergies_notes="Sulfa drugs",
    )
    url = reverse("clinic-patient-consolidated-report", kwargs={"patient_id": patient.id})

    client.force_login(receptionist)
    assert client.get(f"{url}?format=json").status_code == 403

    client.force_login(doctor_a)
    ok_res = client.get(f"{url}?format=json")
    assert ok_res.status_code == 200
    assert ok_res.json()["uhid"] == patient.uhid

    client.force_login(doctor_b)
    assert client.get(f"{url}?format=json").status_code in (400, 403, 404)


@pytest.mark.django_db
def test_analytics_and_integrations_views_authenticated(client):
    tenant_a, branch_a, admin_a = _setup_tenant_and_user(slug="hosp-a-kpi")
    Patient.objects.create(
        tenant_id=tenant_a.id,
        branch_id=branch_a.id,
        uhid=f"UHID-{uuid.uuid4().hex[:6]}",
        full_name="Vikram Joshi",
    )

    client.force_login(admin_a)
    analytics_res = client.get(f"{reverse('analytics-dashboard')}?format=json")
    assert analytics_res.status_code == 200
    assert analytics_res.json()["patients_total"] >= 1

    integrations_res = client.get(reverse("integrations-status"))
    assert integrations_res.status_code == 200
    body = integrations_res.json()
    assert "payments" in body
    assert "storage_backup" in body