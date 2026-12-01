from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import json
from typing import Any, Dict, List, Mapping, Optional, Tuple
import uuid

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from .errors import LicenseError

ALLOWED_MODULES = {
    "HOSPITAL_IPD",
    "CLINIC_OPD",
    "LABORATORY",
    "PHARMACY",
    "BILLING",
    "HR",
    "ANALYTICS",
    "IPD",
}


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64url_decode(segment: str) -> bytes:
    if not segment or not isinstance(segment, str):
        raise LicenseError("malformed_token", "Token segment is missing or invalid.")
    padded = segment + "=" * ((4 - len(segment) % 4) % 4)
    try:
        return base64.urlsafe_b64decode(padded.encode("ascii"))
    except Exception as exc:
        raise LicenseError("malformed_token", "Invalid base64url segment.") from exc


def canonical_json_bytes(obj: Mapping[str, Any]) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def generate_ed25519_keypair() -> Tuple[str, str]:
    """Generate PEM-encoded (private_key_pem, public_key_pem) for an Ed25519 keypair."""
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()
    priv_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")
    pub_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")
    return priv_pem, pub_pem


def load_ed25519_private_key(pem_data: bytes | str) -> Ed25519PrivateKey:
    raw = pem_data.encode("utf-8") if isinstance(pem_data, str) else pem_data
    key = serialization.load_pem_private_key(raw, password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise LicenseError("invalid_key", "Expected an Ed25519 private key.")
    return key


def load_ed25519_public_key(pem_data: bytes | str) -> Ed25519PublicKey:
    raw = pem_data.encode("utf-8") if isinstance(pem_data, str) else pem_data
    key = serialization.load_pem_public_key(raw)
    if not isinstance(key, Ed25519PublicKey):
        raise LicenseError("invalid_key", "Expected an Ed25519 public key.")
    return key


def _parse_iso_utc(raw_value: Any, field_name: str) -> datetime:
    if not isinstance(raw_value, str) or not raw_value.strip():
        raise LicenseError("missing_claim", f"Missing {field_name}.")
    try:
        dt = datetime.fromisoformat(raw_value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise LicenseError("invalid_timestamp", f"Invalid ISO-8601 timestamp for {field_name}.") from exc
    if dt.tzinfo is None:
        raise LicenseError("naive_timestamp", f"{field_name} must include timezone information.")
    return dt.astimezone(timezone.utc)


def _validate_uuid(raw_value: Any, field_name: str) -> str:
    if not isinstance(raw_value, str) or not raw_value.strip():
        raise LicenseError("missing_claim", f"Missing {field_name}.")
    try:
        return str(uuid.UUID(raw_value.strip()))
    except ValueError as exc:
        raise LicenseError("invalid_uuid", f"Invalid UUID for {field_name}.") from exc


def build_license_payload(
    *,
    customer_name: str,
    tenant_id: str,
    installation_id: str,
    plan_code: str,
    modules: List[str],
    branch_limit: int = 1,
    days: Optional[int] = 365,
    issued_at: Optional[datetime] = None,
    expires_at: Optional[datetime] = None,
    license_id: Optional[str] = None,
    extra_claims: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if not customer_name or not str(customer_name).strip():
        raise LicenseError("missing_claim", "customer_name is required.")
    if not plan_code or not str(plan_code).strip():
        raise LicenseError("missing_claim", "plan_code is required.")
    if not isinstance(branch_limit, int) or isinstance(branch_limit, bool) or branch_limit < 1:
        raise LicenseError("invalid_branch_limit", "branch_limit must be an integer >= 1.")
    if not modules or not isinstance(modules, list) or not all(m in ALLOWED_MODULES for m in modules):
        raise LicenseError("invalid_modules", "One or more modules are invalid or not allowed.")

    valid_tenant = _validate_uuid(tenant_id, "tenant_id")
    valid_inst = _validate_uuid(installation_id, "installation_id")
    valid_lic_id = _validate_uuid(license_id or str(uuid.uuid4()), "license_id")

    start_dt = (issued_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if expires_at is not None:
        end_dt = expires_at.astimezone(timezone.utc)
    else:
        if days is None or isinstance(days, bool) or days < 1:
            raise LicenseError("invalid_duration", "days must be a positive integer when expires_at is not provided.")
        end_dt = start_dt + timedelta(days=days)

    if end_dt <= start_dt:
        raise LicenseError("invalid_validity_window", "expires_at must be after issued_at.")

    payload: Dict[str, Any] = {
        "license_id": valid_lic_id,
        "customer_name": str(customer_name).strip(),
        "tenant_id": valid_tenant,
        "installation_id": valid_inst,
        "plan_code": str(plan_code).strip(),
        "branch_limit": branch_limit,
        "modules": list(modules),
        "issued_at": start_dt.isoformat(),
        "expires_at": end_dt.isoformat(),
    }
    if extra_claims:
        for k, v in extra_claims.items():
            if k not in payload:
                payload[k] = v
    return payload


def sign_license_payload(
    *,
    private_key: Ed25519PrivateKey,
    kid: str,
    payload: Mapping[str, Any],
) -> str:
    if not kid or not isinstance(kid, str):
        raise LicenseError("missing_kid", "Key identifier (kid) is required.")

    header = {"alg": "EdDSA", "typ": "ONECARE-LIC-1", "kid": kid}
    header_b64 = _b64url_encode(canonical_json_bytes(header))
    payload_b64 = _b64url_encode(canonical_json_bytes(payload))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    signature = private_key.sign(signing_input)
    return f"{header_b64}.{payload_b64}.{_b64url_encode(signature)}"


def verify_license_token(
    *,
    token: str,
    public_keys: Mapping[str, Ed25519PublicKey],
    expected_tenant_id: Optional[str] = None,
    expected_installation_id: Optional[str] = None,
    now_utc: Optional[datetime] = None,
    allow_expired: bool = False,
) -> Dict[str, Any]:
    """
    Verifies an Ed25519-signed license token and returns a dict with verified payload
    plus metadata (`_kid`, `_is_expired`, `_expires_at_dt`).
    """
    if not isinstance(token, str) or not token.strip():
        raise LicenseError("empty_token", "License token cannot be empty.")

    parts = token.strip().split(".")
    if len(parts) != 3:
        raise LicenseError("malformed_token", "Token must contain header, payload, and signature.")

    header_b64, payload_b64, sig_b64 = parts
    header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
    payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    signature = _b64url_decode(sig_b64)

    if not isinstance(header, dict) or not isinstance(payload, dict):
        raise LicenseError("malformed_token", "Decoded header and payload must be JSON objects.")

    if header.get("alg") != "EdDSA" or header.get("typ") != "ONECARE-LIC-1":
        raise LicenseError("unsupported_header", "Unsupported token algorithm or type.")

    kid = header.get("kid")
    if not kid or not isinstance(kid, str) or kid not in public_keys:
        raise LicenseError("unknown_kid", "Unknown or untrusted key ID.")

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    try:
        public_keys[kid].verify(signature, signing_input)
    except InvalidSignature as exc:
        raise LicenseError("invalid_signature", "Signature verification failed.") from exc

    _validate_uuid(payload.get("license_id"), "license_id")
    token_tenant = _validate_uuid(payload.get("tenant_id"), "tenant_id")
    token_installation = _validate_uuid(payload.get("installation_id"), "installation_id")

    if expected_tenant_id is not None:
        if token_tenant != _validate_uuid(expected_tenant_id, "expected_tenant_id"):
            raise LicenseError("tenant_mismatch", "Token tenant_id does not match expected tenant.")

    if expected_installation_id is not None:
        if token_installation != _validate_uuid(expected_installation_id, "expected_installation_id"):
            raise LicenseError("installation_mismatch", "Token installation_id does not match expected installation.")

    issued_at = _parse_iso_utc(payload.get("issued_at"), "issued_at")
    expires_at = _parse_iso_utc(payload.get("expires_at"), "expires_at")
    if expires_at <= issued_at:
        raise LicenseError("invalid_validity_window", "expires_at must be later than issued_at.")

    current_time = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    is_expired = current_time >= expires_at
    if is_expired and not allow_expired:
        raise LicenseError("expired_token", "License token has expired.")

    modules = payload.get("modules")
    if not isinstance(modules, list) or not modules or not all(isinstance(m, str) and m in ALLOWED_MODULES for m in modules):
        raise LicenseError("invalid_modules", "Token modules list is invalid.")

    branch_limit = payload.get("branch_limit")
    if not isinstance(branch_limit, int) or isinstance(branch_limit, bool) or branch_limit < 1:
        raise LicenseError("invalid_branch_limit", "Token branch_limit must be >= 1.")

    verified = dict(payload)
    verified["_kid"] = kid
    verified["_is_expired"] = is_expired
    verified["_expires_at_dt"] = expires_at
    return verified