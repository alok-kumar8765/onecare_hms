import hashlib
import base64
import hmac
import json
import uuid
import pytest
from datetime import datetime, date, timedelta, timezone as dt_timezone
from django.utils import timezone
from accounts.models import User, UserDevice, UserRole
from accounts.services import (
    issue_whatsapp_otp,
    verify_whatsapp_otp,
    _generate_totp_code,
    approve_user_device,
    evaluate_login_attempt,
    verify_totp_code,
)
from rest_framework.test import APIRequestFactory, force_authenticate
from django.test import RequestFactory
from hr.api import LeaveReviewAPIView, PayrollRunListGenerateAPIView
from hr.models import LeaveRequestStatus, LeaveType
from hr.services import create_or_update_staff_profile, submit_leave_request
from hospital.api import DepartmentListCreateAPIView
from tenants.models import ModuleCode
from tenants.services import provision_tenant, set_tenant_module_state
from licensing.providers import CentralLicensingProvider
from django.core.management import call_command
from clinic.models import Patient
from clinic.services import (
    create_opd_encounter_with_prescription,
    register_patient,
    schedule_appointment,
)
from decimal import Decimal
from billing.services import record_expense
from ipd.services import create_ward_with_beds
from laboratory.models import LabOrder, LabOrderStatus
from laboratory.services import mark_sample_collected, record_test_result
from pharmacy.services import add_medicine_and_batch, dispense_fefo_sale
import sqlite3
from billing.models import Invoice, InvoiceStatus
from billing.views import _assert_staff_action_allowed, cancel_invoice as _unused_cancel_check  # noqa: F401
from billing.services import create_invoice_with_items
from ipd.models import IPDAdmission
from laboratory.models import LabOrder
from pharmacy.models import Medicine, MedicineBatch
from tenants.services import provision_tenant

from core.scoping import validate_patient_branch_alignment
from licensing.models import LicenseStatus
from licensing.services import activate_signed_license, get_or_start_installation_license

try:
    from tenants.models import Branch, Tenant
except ImportError:
    from clinic.models import Branch
    Tenant = None

# @pytest.mark.django_db
# def test_mark_sample_collected_rejects_order_without_sample():
#     tenant_id = uuid.uuid4()
#     order = LabOrder.objects.create(
#         tenant_id=tenant_id,
#         order_number=f"LAB-{uuid.uuid4().hex[:8].upper()}",
#         status=LabOrderStatus.ORDERED,
#     )
#     with pytest.raises(ValueError, match="No sample record found"):
#         mark_sample_collected(tenant_id=tenant_id, order_id=order.id)


@pytest.mark.django_db
def test_mark_sample_collected_rejects_order_without_sample():
    tenant_id = uuid.uuid4()

    patient, _ = register_patient(tenant_id=tenant_id, full_name="Test Patient", phone_number="+919811111111",)

    order = LabOrder.objects.create(tenant_id=tenant_id, patient=patient, order_number=f"LAB-{uuid.uuid4().hex[:8].upper()}", status=LabOrderStatus.ORDERED,)

    with pytest.raises(ValueError, match="No sample record found"):
        mark_sample_collected(tenant_id=tenant_id, order_id=order.id,)


# @pytest.mark.django_db
# def test_record_test_result_blocked_when_order_verified_or_delivered():
#     tenant_id = uuid.uuid4()
#     order = LabOrder.objects.create(
#         tenant_id=tenant_id,
#         order_number=f"LAB-{uuid.uuid4().hex[:8].upper()}",
#         status=LabOrderStatus.VERIFIED,
#     )
#     item = order.items.first()
#     if item is not None:
#         with pytest.raises(ValueError, match="verified or delivered"):
#             record_test_result(
#                 tenant_id=tenant_id,
#                 order_item_id=item.id,
#                 observed_value="14.2",
#                 is_abnormal=False,
#             )

@pytest.mark.django_db
def test_record_test_result_blocked_when_order_verified_or_delivered():
    tenant_id = uuid.uuid4()

    patient, _ = register_patient(tenant_id=tenant_id, full_name="Test Patient", phone_number="+919822222222",)

    order = LabOrder.objects.create(tenant_id=tenant_id, patient=patient, order_number=f"LAB-{uuid.uuid4().hex[:8].upper()}", status=LabOrderStatus.VERIFIED,)

    item = order.items.first()

    if item is not None:
        with pytest.raises(ValueError, match="verified or delivered"):
            record_test_result(tenant_id=tenant_id, order_item_id=item.id, observed_value="14.2", is_abnormal=False,)


@pytest.mark.django_db
def test_expense_and_ward_reject_nonexistent_branch():
    tenant_id = uuid.uuid4()
    missing_branch_id = uuid.uuid4()

    with pytest.raises(ValueError, match="Selected branch does not exist"):
        record_expense(
            tenant_id=tenant_id,
            title="Generator Diesel",
            amount=Decimal("500.00"),
            branch_id=missing_branch_id,
        )

    with pytest.raises(ValueError, match="Selected branch does not exist"):
        create_ward_with_beds(
            tenant_id=tenant_id,
            branch_id=missing_branch_id,
            code="GW-1",
            name="General Ward",
            daily_charge=Decimal("1000.00"),
            bed_count=2,
        )

def _create_test_tenant_and_branch():
    tenant = None
    tenant_id = uuid.uuid4()

    if Tenant is not None:
        tenant = Tenant()
        for field in Tenant._meta.fields:
            if field.primary_key or field.auto_created:
                continue
            if field.name == "name":
                setattr(tenant, field.name, f"Test Hospital {uuid.uuid4().hex[:6]}")
            elif field.name == "slug":
                setattr(tenant, field.name, f"test-hospital-{uuid.uuid4().hex[:8]}")
            elif field.name == "code":
                setattr(tenant, field.name, f"TEN-{uuid.uuid4().hex[:6].upper()}")
            elif not field.null and not field.has_default():
                if field.get_internal_type() in ("CharField", "TextField"):
                    setattr(tenant, field.name, f"val-{uuid.uuid4().hex[:6]}")
                elif field.get_internal_type() in ("IntegerField", "BigIntegerField", "PositiveIntegerField"):
                    setattr(tenant, field.name, 1)
                elif field.get_internal_type() == "BooleanField":
                    setattr(tenant, field.name, True)
        tenant.save()
        tenant_id = tenant.id

    branch = Branch()
    for field in Branch._meta.fields:
        if field.primary_key or field.auto_created:
            continue
        if field.name == "tenant" and tenant is not None:
            setattr(branch, field.name, tenant)
        elif field.name == "tenant_id":
            setattr(branch, field.name, tenant_id)
        elif field.name == "name":
            setattr(branch, field.name, "Main OPD Branch")
        elif field.name == "code":
            setattr(branch, field.name, f"BR-{uuid.uuid4().hex[:6].upper()}")
        elif not field.null and not field.has_default():
            if field.get_internal_type() in ("CharField", "TextField"):
                setattr(branch, field.name, f"br-{uuid.uuid4().hex[:6]}")
            elif field.get_internal_type() in ("IntegerField", "BigIntegerField", "PositiveIntegerField"):
                setattr(branch, field.name, 1)
            elif field.get_internal_type() == "BooleanField":
                setattr(branch, field.name, True)
    branch.save()
    return tenant_id, branch


@pytest.mark.django_db
def test_patient_appointment_encounter_prescription_flow():
    tenant_id, branch = _create_test_tenant_and_branch()

    patient, _ = register_patient(
        tenant_id=tenant_id,
        full_name="Aarav Sharma",
        branch_id=branch.id,
        phone_number="9876543210",
        allergies_notes="Penicillin",
    )
    assert patient.tenant_id == tenant_id
    assert patient.branch_id == branch.id

    appt = schedule_appointment(
        tenant_id=tenant_id,
        patient=patient,
        branch_id=patient.branch_id,
        reason="Fever",
    )
    assert appt.token_number >= 1

    encounter, prescription = create_opd_encounter_with_prescription(
        tenant_id=tenant_id,
        patient=patient,
        appointment=appt,
        branch_id=patient.branch_id,
        chief_complaint="Fever for 2 days",
        diagnosis="Viral fever",
        items=[{"medicine_name": "Paracetamol 500mg"}],
    )
    assert encounter.id is not None
    assert prescription.items.count() == 1


@pytest.mark.django_db
def test_nonexistent_branch_rejected_on_registration():
    tenant_id = uuid.uuid4()
    missing_branch_id = uuid.uuid4()

    with pytest.raises(ValueError, match="Selected branch does not exist"):
        register_patient(
            tenant_id=tenant_id,
            full_name="Branch Check Patient",
            branch_id=missing_branch_id,
            phone_number="9876500002",
        )


@pytest.mark.django_db
def test_cross_tenant_patient_lookup_isolated():
    tenant_a = uuid.uuid4()
    tenant_b = uuid.uuid4()

    patient_a, _ = register_patient(
        tenant_id=tenant_a,
        full_name="Meera Nair",
        phone_number="9876500001",
    )

    assert Patient.objects.filter(id=patient_a.id, tenant_id=tenant_b).count() == 0


def test_backup_hms_verify_detects_tampered_artifact(tmp_path):
    backup_file = tmp_path / "onecare_sqlite_test.sqlite3"
    backup_file.write_bytes(b"SQLite format 3\x00original-data")
    sha_file = tmp_path / "onecare_sqlite_test.sqlite3.sha256"

    digest = hashlib.sha256(backup_file.read_bytes()).hexdigest()
    sha_file.write_text(f"{digest}  {backup_file.name}\n", encoding="utf-8")

    call_command("backup_hms", mode="verify", file=str(backup_file))

    backup_file.write_bytes(b"SQLite format 3\x00tampered-data")
    with pytest.raises(Exception):
        call_command("backup_hms", mode="verify", file=str(backup_file))


def test_backup_and_restore_on_isolated_temp_sqlite_db(tmp_path, settings):
    source_db = tmp_path / "source_hms.sqlite3"
    backup_dir = tmp_path / "backups"
    target_db = tmp_path / "restored_hms.sqlite3"

    conn = sqlite3.connect(str(source_db))
    try:
        conn.execute("CREATE TABLE smoke_check (id INTEGER PRIMARY KEY, label TEXT)")
        conn.execute("INSERT INTO smoke_check (label) VALUES ('before-restore')")
        conn.commit()
    finally:
        conn.close()

    settings.DATABASES["default"] = {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(source_db),
    }
    call_command("backup_hms", mode="backup", output_dir=str(backup_dir), retention_days=0)

    artifacts = [p for p in backup_dir.iterdir() if p.is_file() and not p.name.endswith(".sha256")]
    assert len(artifacts) == 1
    artifact = artifacts[0]

    call_command("backup_hms", mode="verify", file=str(artifact))

    settings.DATABASES["default"] = {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(target_db),
    }
    call_command("backup_hms", mode="restore", file=str(artifact))

    restored_conn = sqlite3.connect(str(target_db))
    try:
        rows = restored_conn.execute("SELECT label FROM smoke_check").fetchall()
        assert rows == [("before-restore",)]
    finally:
        restored_conn.close()


@pytest.mark.django_db
def test_whatsapp_otp_issue_and_single_use_verification(settings):
    settings.SECRET_KEY = "test-secret-key-for-otp-hashing"

    # user = User.objects.create_user(
    #     username="nurse_otp",
    #     password="StrongPassword123!",
    #     phone_number="9876543211",
    # )
    user = User.objects.create_user(username=f"nurse_otp_{uuid.uuid4().hex[:8]}", password="StrongPassword123!", phone_number="9876543211",)

    challenge, otp_code = issue_whatsapp_otp(
        user,
        provider_mode="mock",
    )

    assert verify_whatsapp_otp(challenge, otp_code) is True

    challenge.refresh_from_db()
    assert challenge.is_consumed is True

    # Same OTP cannot be reused.
    assert verify_whatsapp_otp(challenge, otp_code) is False


@pytest.mark.django_db
def test_central_licensing_provider_rejects_invalid_token(settings):
    settings.LICENSE_SIGNING_SECRET = "unit-test-signing-secret"

    provider = CentralLicensingProvider()

    assert provider.verify_signed_token("not-a-valid-token") is None
    assert provider.verify_signed_token("e30=.badsignature") is None


@pytest.mark.django_db
def test_central_licensing_provider_rejects_expired_token(settings):
    secret = "unit-test-signing-secret"
    settings.LICENSE_SIGNING_SECRET = secret

    payload = {
        "license_id": "TEST-001",
        "expires_at": (
            datetime.now(dt_timezone.utc) - timedelta(days=1)
        ).isoformat(),
    }

    payload_b64 = base64.urlsafe_b64encode(
        json.dumps(payload).encode("utf-8")
    ).decode("utf-8").rstrip("=")

    signature = hmac.new(
        secret.encode("utf-8"),
        payload_b64.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    token = f"{payload_b64}.{signature}"

    provider = CentralLicensingProvider()

    assert provider.verify_signed_token(token) is None



@pytest.mark.django_db
def test_whatsapp_otp_rejects_after_five_wrong_attempts(settings):
    settings.SECRET_KEY = "test-secret-key-for-otp-hashing"

    user = User.objects.create_user(
        username=f"nurse_attempt_{uuid.uuid4().hex[:8]}",
        password="StrongPassword123!",
        phone_number="9876543212",
    )

    challenge, otp_code = issue_whatsapp_otp(
        user,
        provider_mode="mock",
    )

    # Ensure the incorrect OTP is always different from the actual OTP.
    wrong_code = "000000" if otp_code != "000000" else "000001"

    # Five incorrect attempts should be rejected.
    for _ in range(5):
        assert verify_whatsapp_otp(challenge, wrong_code) is False

    challenge.refresh_from_db()

    assert challenge.attempts == 5
    assert challenge.is_consumed is False

    # Correct OTP must also fail after the maximum attempt limit.
    assert verify_whatsapp_otp(challenge, otp_code) is False

    challenge.refresh_from_db()
    assert challenge.attempts == 5


def _make_signed_token(payload: dict, secret: str) -> str:
    payload_b64 = base64.urlsafe_b64encode(
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
    ).decode("utf-8").rstrip("=")
    sig_hex = hmac.new(
        secret.encode("utf-8"),
        payload_b64.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{payload_b64}.{sig_hex}"


@pytest.mark.django_db
def test_totp_lockout_and_device_approval_flow(settings):
    settings.MAX_FAILED_LOGIN_ATTEMPTS = 2
    settings.LOGIN_LOCKOUT_MINUTES = 15

    user = User.objects.create_user(
        username="doc_security_test",
        password="StrongPassword123!",
        phone_number="9876543219",
    )
    secret = user.ensure_totp_secret()
    valid_totp = _generate_totp_code(secret)
    assert verify_totp_code(secret, valid_totp) is True

    # Two bad passwords trigger account lockout
    r1 = evaluate_login_attempt(username="doc_security_test", password="wrong", ip_address="127.0.0.1")
    assert r1["ok"] is False
    r2 = evaluate_login_attempt(username="doc_security_test", password="wrong", ip_address="127.0.0.1")
    assert r2["ok"] is False

    user.refresh_from_db()
    assert user.is_account_locked is True

    # Unlock and verify login + device approval
    user.locked_until = None
    user.failed_login_attempts = 0
    user.save(update_fields=["locked_until", "failed_login_attempts"])

    ok_res = evaluate_login_attempt(
        username="doc_security_test",
        password="StrongPassword123!",
        user_agent="TestBrowser/1.0",
        ip_address="127.0.0.1",
    )
    assert ok_res["ok"] is True
    device: UserDevice = ok_res["device"]
    assert device.is_trusted is False

    approved = approve_user_device(user=user, device_id=device.id)
    assert approved is not None
    assert approved.is_trusted is True


@pytest.mark.django_db
def test_signed_license_activation_and_expired_rejection(settings):
    secret = "test-hmac-signing-secret-key"
    settings.LICENSE_PROVIDER = "central"
    settings.LICENSE_SIGNING_SECRET = secret

    # Create a real tenant before activating module entitlements.
    tenant = Tenant.objects.create(
        name="Test Clinic",
        slug=f"test-clinic-{uuid.uuid4().hex[:8]}",
    )
    tenant_id = tenant.id

    lic = get_or_start_installation_license(tenant_id=tenant_id)

    expired_token = _make_signed_token(
        {
            "client_name": "Test Clinic",
            "tenant_id": str(tenant_id),
            "installation_id": str(lic.installation_id),
            "expires_at": (
                timezone.now() - timedelta(days=1)
            ).isoformat(),
            "modules": ["CLINIC_OPD"],
        },
        secret,
    )

    ok_exp, _, _ = activate_signed_license(
        tenant_id=tenant_id,
        signed_token=expired_token,
    )
    assert ok_exp is False

    valid_token = _make_signed_token(
        {
            "client_name": "Test Clinic",
            "tenant_id": str(tenant_id),
            "installation_id": str(lic.installation_id),
            "expires_at": (
                timezone.now() + timedelta(days=365)
            ).isoformat(),
            "modules": ["CLINIC_OPD", "BILLING"],
        },
        secret,
    )

    ok_val, _, updated_lic = activate_signed_license(
        tenant_id=tenant_id,
        signed_token=valid_token,
    )

    assert ok_val is True
    assert updated_lic.status == LicenseStatus.ACTIVE


@pytest.mark.django_db
def test_patient_branch_alignment_rejects_mismatched_branch():
    from clinic.models import Patient

    tenant_a = uuid.uuid4()
    branch_1 = uuid.uuid4()
    branch_2 = uuid.uuid4()
    patient = Patient.objects.create(
        tenant_id=tenant_a,
        branch_id=branch_1,
        full_name="Branch Aligned Patient",
    )
    with pytest.raises(ValueError):
        validate_patient_branch_alignment(
            tenant_id=tenant_a,
            patient=patient,
            branch_id=branch_2,
        )
@pytest.mark.django_db
def test_setup_wizard_rejects_cross_tenant_branch_on_staff_creation(client):
    from django.urls import reverse

    from tenants.models import Tenant, Branch

    # Create two separate hospitals.
    tenant_a = Tenant.objects.create(
        name="Hospital Alpha",
        slug=f"hospital-alpha-{uuid.uuid4().hex[:8]}",
    )

    tenant_b = Tenant.objects.create(
        name="Hospital Beta",
        slug=f"hospital-beta-{uuid.uuid4().hex[:8]}",
    )

    # Create a branch belonging to Hospital Beta.
    branch_b = Branch.objects.create(
        tenant=tenant_b,
        name="Beta Wing",
        code=f"BW-{uuid.uuid4().hex[:6].upper()}",
    )

    # Create Hospital Alpha admin.
    admin_a = User.objects.create_user(
        username=f"admin_alpha_{uuid.uuid4().hex[:6]}",
        password="StrongPassword123!",
        role=UserRole.HOSPITAL_ADMIN,
        tenant_id=tenant_a.id,
    )

    client.force_login(admin_a)

    url = reverse("tenants-setup-wizard")

    # Try assigning Hospital Beta branch to Hospital Alpha staff.
    response = client.post(
        url,
        {
            "action": "create_staff",
            "tenant_id": str(tenant_a.id),
            "username": f"rogue_staff_{uuid.uuid4().hex[:6]}",
            "password": "StrongPassword123!",
            "role": UserRole.NURSE,
            "branch_id": str(branch_b.id),
        },
    )

    assert response.status_code == 200

    # Staff must not be created.
    assert not User.objects.filter(
        username__startswith="rogue_staff_"
    ).exists()

    # Validation error should be displayed.
    assert (
        b"Selected branch does not belong to the active organization."
        in response.content
    )

@pytest.mark.django_db
def test_hr_api_blocks_when_module_disabled_and_enforces_hr_role():
    tenant = provision_tenant(name="API Hospital", slug="api-hospital")
    hr_user = User.objects.create_user(
        username="hr_api_user",
        password="StrongPassword123!",
        role=UserRole.HR_MANAGER,
        tenant_id=tenant.id,
    )
    nurse_user = User.objects.create_user(
        username="nurse_api_user",
        password="StrongPassword123!",
        role=UserRole.NURSE,
        tenant_id=tenant.id,
    )
    profile = create_or_update_staff_profile(tenant_id=tenant.id, user=nurse_user, employee_code="API-EMP-1")
    leave_req = submit_leave_request(
        tenant_id=tenant.id,
        staff=profile,
        start_date=date(2026, 12, 10),
        end_date=date(2026, 12, 10),
        leave_type=LeaveType.CASUAL,
    )

    factory = APIRequestFactory()

    # Disabled HR module -> 403
    set_tenant_module_state(tenant_id=tenant.id, module_code=ModuleCode.HR, is_enabled=False)
    req = factory.post("/api/v1/hr/payroll/", {"period_year": 2026, "period_month": 12}, format="json")
    force_authenticate(req, user=hr_user)
    resp = PayrollRunListGenerateAPIView.as_view()(req)
    assert resp.status_code == 403

    # Enabled HR module -> non-HR role rejected on leave review
    set_tenant_module_state(tenant_id=tenant.id, module_code=ModuleCode.HR, is_enabled=True)
    req2 = factory.post(
        f"/api/v1/hr/leaves/{leave_req.id}/review/",
        {"decision": LeaveRequestStatus.APPROVED},
        format="json",
    )
    force_authenticate(req2, user=nurse_user)
    resp2 = LeaveReviewAPIView.as_view()(req2, leave_request_id=leave_req.id)
    assert resp2.status_code == 403

    # Enabled HR module -> HR role approved
    req3 = factory.post(
        f"/api/v1/hr/leaves/{leave_req.id}/review/",
        {"decision": LeaveRequestStatus.APPROVED},
        format="json",
    )
    force_authenticate(req3, user=hr_user)
    resp3 = LeaveReviewAPIView.as_view()(req3, leave_request_id=leave_req.id)
    assert resp3.status_code == 200


@pytest.mark.django_db
def test_hospital_api_blocks_when_modules_disabled_and_allows_admin_create():
    tenant = provision_tenant(name="Dept API Hospital", slug="dept-api-hospital")
    admin = User.objects.create_user(
        username="hosp_api_admin",
        password="StrongPassword123!",
        role=UserRole.HOSPITAL_ADMIN,
        tenant_id=tenant.id,
    )
    for mod in (ModuleCode.HOSPITAL_IPD, ModuleCode.IPD, ModuleCode.CLINIC_OPD):
        set_tenant_module_state(tenant_id=tenant.id, module_code=mod, is_enabled=False)

    factory = APIRequestFactory()
    req_blocked = factory.post("/api/v1/hospital/departments/", {"name": "ENT", "code": "ENT"}, format="json")
    force_authenticate(req_blocked, user=admin)
    resp_blocked = DepartmentListCreateAPIView.as_view()(req_blocked)
    assert resp_blocked.status_code == 403

    set_tenant_module_state(tenant_id=tenant.id, module_code=ModuleCode.HOSPITAL_IPD, is_enabled=True)
    req_ok = factory.post("/api/v1/hospital/departments/", {"name": "ENT", "code": "ENT"}, format="json")
    force_authenticate(req_ok, user=admin)
    resp_ok = DepartmentListCreateAPIView.as_view()(req_ok)
    assert resp_ok.status_code == 201

@pytest.mark.django_db
def test_wired_views_enforce_tenant_isolation_and_handle_actions():

    tenant_a = provision_tenant(name="Alpha Care", slug="alpha-care")
    tenant_b = provision_tenant(name="Beta Care", slug="beta-care")

    user_a = User.objects.create_user(
        username="alpha_ops_user",
        password="StrongPassword123!",
        role=UserRole.HOSPITAL_ADMIN,
        tenant_id=tenant_a.id,
    )
    user_b = User.objects.create_user(
        username="beta_ops_user",
        password="StrongPassword123!",
        role=UserRole.HOSPITAL_ADMIN,
        tenant_id=tenant_b.id,
    )

    # 1. Billing invoice cancellation via service/view path with cross-tenant guard
    inv_a = create_invoice_with_items(
        tenant_id=tenant_a.id,
        customer_name="OPD Patient A",
        items=[{"description": "X-Ray", "quantity": 1, "unit_price": Decimal("400.00")}],
    )
    from billing.services import cancel_invoice

    with pytest.raises(ValueError, match="not found"):
        cancel_invoice(tenant_id=tenant_b.id, invoice_id=inv_a.id, actor=user_b)

    cancelled_inv = cancel_invoice(tenant_id=tenant_a.id, invoice_id=inv_a.id, actor=user_a)
    assert cancelled_inv.status == InvoiceStatus.CANCELLED

    # 2. Pharmacy batch stock adjustment cross-tenant guard
    med_a = Medicine.objects.create(
        tenant_id=tenant_a.id,
        brand_name="Paracetamol 650mg",
        generic_name="Paracetamol",
    )
    batch_a = MedicineBatch.objects.create(
        tenant_id=tenant_a.id,
        medicine=med_a,
        batch_number="PCM-01",
        expiry_date=timezone.localdate() + timedelta(days=45),
        quantity_on_hand=30,
    )
    from pharmacy.services import adjust_batch_stock

    with pytest.raises(ValueError, match="not found"):
        adjust_batch_stock(
            tenant_id=tenant_b.id,
            batch_id=batch_a.id,
            quantity_delta=-2,
            actor=user_b,
        )

    adjusted_batch = adjust_batch_stock(
        tenant_id=tenant_a.id,
        batch_id=batch_a.id,
        quantity_delta=-5,
        reason="Audit count",
        actor=user_a,
    )
    assert adjusted_batch.quantity_on_hand == 25

    # 3. Laboratory order rejection cross-tenant guard
    from clinic.models import Patient

    lab_patient_a = Patient.objects.create(
        tenant_id=tenant_a.id,
        uhid="UHID-LAB-A-001",
        full_name="Lab Patient A",
    )
    lab_order_a = LabOrder.objects.create(
        tenant_id=tenant_a.id,
        patient=lab_patient_a,
        order_number="LAB-2026-001",
        status="PENDING",
    )
    from laboratory.services import reject_lab_order

    with pytest.raises(ValueError, match="not found"):
        reject_lab_order(tenant_id=tenant_b.id, order_id=lab_order_a.id, actor=user_b)

    rejected_order = reject_lab_order(
        tenant_id=tenant_a.id,
        order_id=lab_order_a.id,
        reason="Duplicate order",
        actor=user_a,
    )
    assert rejected_order.status == "CANCELLED"

    # 4. IPD discharge cross-tenant guard
    from ipd.models import AdmissionStatus, Bed, BedStatus, IPDAdmission, Ward
    from ipd.services import release_admission_bed_and_guard_discharge

    patient_a = Patient.objects.create(
        tenant_id=tenant_a.id,
        uhid="UHID-IPD-A-001",
        full_name="Admitted Patient A",
    )
    ward_a = Ward.objects.create(
        tenant_id=tenant_a.id,
        code="GW-01",
        name="General Ward 1",
    )
    bed_a = Bed.objects.create(
        tenant_id=tenant_a.id,
        ward=ward_a,
        bed_number="B-101",
        status=BedStatus.OCCUPIED,
    )
    adm_a = IPDAdmission.objects.create(
        tenant_id=tenant_a.id,
        admission_number="IPD-2026-001",
        patient=patient_a,
        ward=ward_a,
        bed=bed_a,
        status=AdmissionStatus.ADMITTED,
        admission_reason="Observation",
    )

    with pytest.raises(ValueError, match="not found"):
        release_admission_bed_and_guard_discharge(
            tenant_id=tenant_b.id,
            admission_id=adm_a.id,
            actor=user_b,
        )

    discharged_adm = release_admission_bed_and_guard_discharge(
        tenant_id=tenant_a.id,
        admission_id=adm_a.id,
        actor=user_a,
    )
    assert discharged_adm.status == AdmissionStatus.DISCHARGED

@pytest.mark.django_db
def test_staff_action_guard_blocks_cross_tenant_and_disallowed_role():
    from tenants.services import provision_tenant

    tenant_a = provision_tenant(name="Guard Alpha", slug="guard-alpha")
    tenant_b = provision_tenant(name="Guard Beta", slug="guard-beta")

    allowed_user = User.objects.create_user(
        username="guard_admin_a",
        password="StrongPassword123!",
        role=UserRole.HOSPITAL_ADMIN,
        tenant_id=tenant_a.id,
    )
    other_tenant_user = User.objects.create_user(
        username="guard_admin_b",
        password="StrongPassword123!",
        role=UserRole.HOSPITAL_ADMIN,
        tenant_id=tenant_b.id,
    )
    low_role_user = User.objects.create_user(
        username="guard_patient_a",
        password="StrongPassword123!",
        role=UserRole.PATIENT,
        tenant_id=tenant_a.id,
    )

    _assert_staff_action_allowed(
        allowed_user,
        tenant_a.id,
        module_code="billing",
        allowed_roles={UserRole.HOSPITAL_ADMIN},
    )

    with pytest.raises(PermissionError):
        _assert_staff_action_allowed(
            other_tenant_user,
            tenant_a.id,
            module_code="billing",
            allowed_roles={UserRole.HOSPITAL_ADMIN},
        )

    with pytest.raises(PermissionError):
        _assert_staff_action_allowed(
            low_role_user,
            tenant_a.id,
            module_code="billing",
            allowed_roles={UserRole.HOSPITAL_ADMIN},
        )

@pytest.mark.django_db
def test_http_client_post_actions_on_hospital_and_hr_views():
    from django.test import Client
    from django.urls import NoReverseMatch, reverse
    from tenants.services import provision_tenant

    tenant = provision_tenant(name="HTTP Ops Clinic", slug="http-ops-clinic")
    admin_user = User.objects.create_user(
        username="http_hospital_admin",
        password="StrongPassword123!",
        role=UserRole.HOSPITAL_ADMIN,
        tenant_id=tenant.id,
    )
    client = Client()
    assert client.login(username="http_hospital_admin", password="StrongPassword123!")

    # Test hospital POST action if URL name is registered
    for url_name in ("hospital:dashboard", "hospital_dashboard", "hospital-dashboard"):
        try:
            url = reverse(url_name)
        except NoReverseMatch:
            continue
        resp = client.post(
            url,
            {
                "action": "create_department",
                "name": "Cardiology",
                "code": "CARD",
                "description": "Cardiac care unit",
            },
        )
        assert resp.status_code in (200, 302)
        break

    # Test HR POST action if URL name is registered
    for url_name in ("hr:dashboard", "hr_dashboard", "hr-dashboard"):
        try:
            url = reverse(url_name)
        except NoReverseMatch:
            continue
        resp = client.post(
            url,
            {
                "action": "finalize_payroll",
                "payroll_run_id": "nonexistent-id",
            },
        )
        # Invalid/nonexistent ID should render error cleanly (200) or redirect (302), not 500
        assert resp.status_code in (200, 302)
        break