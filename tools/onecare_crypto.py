from __future__ import annotations

import base64
from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Mapping, Optional, Tuple
import uuid

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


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


class LicenseVerificationError(ValueError):
    """Raised with a specific reason code when token verification fails."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64url_decode(segment: str) -> bytes:
    if not segment or not isinstance(segment, str):
        raise LicenseVerificationError("malformed_token", "Token segment is empty or invalid.")
    padded = segment + "=" * ((4 - len(segment) % 4) % 4)
    try:
        return base64.urlsafe_b64decode(padded.encode("ascii"))
    except Exception as exc:
        raise LicenseVerificationError("malformed_token", "Invalid base64url encoding.") from exc


def canonical_json_bytes(data: Mapping[str, Any]) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def load_ed25519_private_key(pem_or_der: bytes | str) -> Ed25519PrivateKey:
    raw = pem_or_der.encode("utf-8") if isinstance(pem_or_der, str) else pem_or_der
    key = serialization.load_pem_private_key(raw, password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise LicenseVerificationError("invalid_key_type", "Expected an Ed25519 private key.")
    return key


def load_ed25519_public_key(pem_or_der: bytes | str) -> Ed25519PublicKey:
    raw = pem_or_der.encode("utf-8") if isinstance(pem_or_der, str) else pem_or_der
    key = serialization.load_pem_public_key(raw)
    if not isinstance(key, Ed25519PublicKey):
        raise LicenseVerificationError("invalid_key_type", "Expected an Ed25519 public key.")
    return key


def sign_license_payload(
    *,
    private_key: Ed25519PrivateKey,
    kid: str,
    payload: Dict[str, Any],
) -> str:
    if not kid or not isinstance(kid, str):
        raise ValueError("A non-empty key identifier (kid) is required.")

    header = {"alg": "EdDSA", "typ": "ONECARE-LIC-V1", "kid": kid}
    header_b64 = _b64url_encode(canonical_json_bytes(header))
    payload_b64 = _b64url_encode(canonical_json_bytes(payload))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    signature = private_key.sign(signing_input)
    sig_b64 = _b64url_encode(signature)
    return f"{header_b64}.{payload_b64}.{sig_b64}"


def _parse_iso_utc(value: Any, field_name: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise LicenseVerificationError("missing_claim", f"Missing or invalid {field_name}.")
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise LicenseVerificationError("invalid_timestamp", f"Invalid {field_name} timestamp.") from exc
    if dt.tzinfo is None:
        raise LicenseVerificationError("naive_timestamp", f"{field_name} must include timezone info.")
    return dt.astimezone(timezone.utc)


def _validate_uuid(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise LicenseVerificationError("missing_claim", f"Missing {field_name}.")
    try:
        return str(uuid.UUID(value.strip()))
    except ValueError as exc:
        raise LicenseVerificationError("invalid_uuid", f"Invalid UUID for {field_name}.") from exc


def verify_license_token(
    *,
    token: str,
    public_keys_by_kid: Mapping[str, Ed25519PublicKey],
    expected_tenant_id: Optional[str] = None,
    expected_installation_id: Optional[str] = None,
    now_utc: Optional[datetime] = None,
) -> Dict[str, Any]:
    if not isinstance(token, str) or not token.strip():
        raise LicenseVerificationError("empty_token", "License token is required.")

    parts = token.strip().split(".")
    if len(parts) != 3:
        raise LicenseVerificationError("malformed_token", "Token must have three dot-separated segments.")

    header_b64, payload_b64, sig_b64 = parts

    try:
        header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        signature = _b64url_decode(sig_b64)
    except LicenseVerificationError:
        raise
    except Exception as exc:
        raise LicenseVerificationError("malformed_token", "Unable to decode token JSON.") from exc

    if not isinstance(header, dict) or not isinstance(payload, dict):
        raise LicenseVerificationError("malformed_token", "Token header and payload must be JSON objects.")

    if header.get("alg") != "EdDSA" or header.get("typ") != "ONECARE-LIC-V1":
        raise LicenseVerificationError("unsupported_header", "Unsupported token algorithm or type.")

    kid = header.get("kid")
    if not kid or not isinstance(kid, str) or kid not in public_keys_by_kid:
        raise LicenseVerificationError("unknown_kid", "Unknown or untrusted signing key ID.")

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    try:
        public_keys_by_kid[kid].verify(signature, signing_input)
    except InvalidSignature as exc:
        raise LicenseVerificationError("invalid_signature", "Ed25519 signature verification failed.") from exc

    # Required claims & binding checks
    _validate_uuid(payload.get("license_id"), "license_id")
    token_tenant = _validate_uuid(payload.get("tenant_id"), "tenant_id")
    token_installation = _validate_uuid(payload.get("installation_id"), "installation_id")

    if expected_tenant_id is not None:
        if token_tenant != _validate_uuid(expected_tenant_id, "expected_tenant_id"):
            raise LicenseVerificationError("tenant_mismatch", "Token tenant_id does not match target tenant.")

    if expected_installation_id is not None:
        if token_installation != _validate_uuid(expected_installation_id, "expected_installation_id"):
            raise LicenseVerificationError(
                "installation_mismatch",
                "Token installation_id does not match target installation.",
            )

    issued_at = _parse_iso_utc(payload.get("issued_at"), "issued_at")
    expires_at = _parse_iso_utc(payload.get("expires_at"), "expires_at")
    current_time = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)

    if expires_at <= issued_at:
        raise LicenseVerificationError("invalid_validity_window", "Expiry timestamp must be after issue timestamp.")

    if current_time >= expires_at:
        raise LicenseVerificationError("expired_token", "License token has expired.")

    modules = payload.get("modules")
    if not isinstance(modules, list) or not all(isinstance(m, str) and m in ALLOWED_MODULES for m in modules):
        raise LicenseVerificationError("invalid_modules", "Token contains invalid or unsupported module codes.")

    branch_limit = payload.get("branch_limit")
    if branch_limit is not None and (not isinstance(branch_limit, int) or isinstance(branch_limit, bool) or branch_limit < 1):
        raise LicenseVerificationError("invalid_branch_limit", "branch_limit must be a positive integer.")

    return payload