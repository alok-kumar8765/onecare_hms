from datetime import datetime, timedelta, timezone
import uuid
import pytest

from onecare_licensing import (
    EvaluationResult,
    LicenseError,
    build_license_payload,
    evaluate_license_state,
    generate_ed25519_keypair,
    load_ed25519_private_key,
    load_ed25519_public_key,
    sign_license_payload,
    verify_license_token,
)


def test_ed25519_keypair_generation_and_loading():
    priv_pem, pub_pem = generate_ed25519_keypair()
    assert "BEGIN PRIVATE KEY" in priv_pem
    assert "BEGIN PUBLIC KEY" in pub_pem
    assert pub_pem not in priv_pem or "PRIVATE KEY" in priv_pem

    priv_key = load_ed25519_private_key(priv_pem)
    pub_key = load_ed25519_public_key(pub_pem)
    assert priv_key is not None
    assert pub_key is not None


def test_build_license_payload_and_verify():
    priv_pem, pub_pem = generate_ed25519_keypair()
    priv_key = load_ed25519_private_key(priv_pem)
    pub_key = load_ed25519_public_key(pub_pem)

    tenant_id = str(uuid.uuid4())
    installation_id = str(uuid.uuid4())
    now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)

    payload = build_license_payload(
        customer_name="City Care Hospital",
        tenant_id=tenant_id,
        installation_id=installation_id,
        plan_code="ANNUAL",
        modules=["CLINIC_OPD", "BILLING"],
        branch_limit=3,
        days=365,
        issued_at=now,
    )
    token = sign_license_payload(private_key=priv_key, kid="owner-key-2026-12", payload=payload)

    verified = verify_license_token(
        token=token,
        public_keys={"owner-key-2026-12": pub_key},
        expected_tenant_id=tenant_id,
        expected_installation_id=installation_id,
        now_utc=now + timedelta(days=1),
    )
    assert verified["tenant_id"] == tenant_id
    assert verified["installation_id"] == installation_id
    assert verified["_kid"] == "owner-key-2026-12"
    assert verified["_is_expired"] is False


def test_reject_invalid_signature():
    priv_pem, pub_pem = generate_ed25519_keypair()
    other_priv_pem, _ = generate_ed25519_keypair()
    wrong_signer = load_ed25519_private_key(other_priv_pem)
    pub_key = load_ed25519_public_key(pub_pem)

    payload = build_license_payload(
        customer_name="Apex Clinic",
        tenant_id=str(uuid.uuid4()),
        installation_id=str(uuid.uuid4()),
        plan_code="MONTHLY",
        modules=["CLINIC_OPD"],
        days=30,
    )
    forged_token = sign_license_payload(private_key=wrong_signer, kid="k1", payload=payload)

    with pytest.raises(LicenseError) as exc:
        verify_license_token(token=forged_token, public_keys={"k1": pub_key})
    assert exc.value.code == "invalid_signature"


def test_reject_unknown_kid():
    priv_pem, pub_pem = generate_ed25519_keypair()
    priv_key = load_ed25519_private_key(priv_pem)
    pub_key = load_ed25519_public_key(pub_pem)

    payload = build_license_payload(
        customer_name="Apex Clinic",
        tenant_id=str(uuid.uuid4()),
        installation_id=str(uuid.uuid4()),
        plan_code="QUARTERLY",
        modules=["CLINIC_OPD"],
        days=90,
    )
    token = sign_license_payload(private_key=priv_key, kid="untrusted-kid", payload=payload)

    with pytest.raises(LicenseError) as exc:
        verify_license_token(token=token, public_keys={"active-kid": pub_key})
    assert exc.value.code == "unknown_kid"


def test_reject_wrong_tenant_and_wrong_installation():
    priv_pem, pub_pem = generate_ed25519_keypair()
    priv_key = load_ed25519_private_key(priv_pem)
    pub_key = load_ed25519_public_key(pub_pem)

    real_tenant = str(uuid.uuid4())
    real_inst = str(uuid.uuid4())
    payload = build_license_payload(
        customer_name="Metro Health",
        tenant_id=real_tenant,
        installation_id=real_inst,
        plan_code="HALF_YEARLY",
        modules=["BILLING"],
        days=180,
    )
    token = sign_license_payload(private_key=priv_key, kid="k1", payload=payload)

    with pytest.raises(LicenseError) as exc_t:
        verify_license_token(
            token=token,
            public_keys={"k1": pub_key},
            expected_tenant_id=str(uuid.uuid4()),
        )
    assert exc_t.value.code == "tenant_mismatch"

    with pytest.raises(LicenseError) as exc_i:
        verify_license_token(
            token=token,
            public_keys={"k1": pub_key},
            expected_installation_id=str(uuid.uuid4()),
        )
    assert exc_i.value.code == "installation_mismatch"


def test_expired_license_metadata_non_blocking_policy():
    priv_pem, pub_pem = generate_ed25519_keypair()
    priv_key = load_ed25519_private_key(priv_pem)
    pub_key = load_ed25519_public_key(pub_pem)

    issued = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)
    expires = datetime(2026, 2, 1, 0, 0, tzinfo=timezone.utc)
    check_time = datetime(2026, 3, 1, 0, 0, tzinfo=timezone.utc)

    payload = build_license_payload(
        customer_name="Legacy Clinic",
        tenant_id=str(uuid.uuid4()),
        installation_id=str(uuid.uuid4()),
        plan_code="MONTHLY",
        modules=["CLINIC_OPD"],
        issued_at=issued,
        expires_at=expires,
    )
    token = sign_license_payload(private_key=priv_key, kid="k1", payload=payload)

    verified = verify_license_token(
        token=token,
        public_keys={"k1": pub_key},
        now_utc=check_time,
        allow_expired=True,
    )
    assert verified["_is_expired"] is True

    result: EvaluationResult = evaluate_license_state(
        is_trial=False,
        is_revoked=False,
        expires_at=expires,
        now=check_time,
    )
    assert result.state == "EXPIRED"
    assert result.is_expired is True
    assert result.is_operational is True