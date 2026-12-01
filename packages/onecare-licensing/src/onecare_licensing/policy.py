from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass(frozen=True)
class EvaluationResult:
    """
    Non-blocking by default on ordinary trial or subscription expiry so host applications
    and patient records remain operational while surfacing expiry/renewal states.
    Explicit revocation is always surfaced distinctly.
    """

    state: str
    is_operational: bool
    is_expired: bool
    is_revoked: bool
    message: str
    expires_at: Optional[datetime] = None


def evaluate_license_state(
    *,
    is_trial: bool,
    is_revoked: bool,
    expires_at: Optional[datetime],
    now: datetime,
    block_on_expiry: bool = False,
) -> EvaluationResult:
    if is_revoked:
        return EvaluationResult(
            state="REVOKED",
            is_operational=not block_on_expiry,
            is_expired=bool(expires_at and now >= expires_at),
            is_revoked=True,
            message="License has been explicitly revoked.",
            expires_at=expires_at,
        )

    is_expired = bool(expires_at and now >= expires_at)

    if is_trial:
        if is_expired:
            return EvaluationResult(
                state="TRIAL_EXPIRED",
                is_operational=not block_on_expiry,
                is_expired=True,
                is_revoked=False,
                message="7-day free trial period has ended; HMS operations remain available.",
                expires_at=expires_at,
            )
        return EvaluationResult(
            state="TRIAL_ACTIVE",
            is_operational=True,
            is_expired=False,
            is_revoked=False,
            message="7-day free trial is active.",
            expires_at=expires_at,
        )

    if is_expired:
        return EvaluationResult(
            state="EXPIRED",
            is_operational=not block_on_expiry,
            is_expired=True,
            is_revoked=False,
            message="Subscription has expired; HMS operations and patient records remain accessible.",
            expires_at=expires_at,
        )

    return EvaluationResult(
        state="ACTIVE",
        is_operational=True,
        is_expired=False,
        is_revoked=False,
        message="Licensed subscription is active.",
        expires_at=expires_at,
    )