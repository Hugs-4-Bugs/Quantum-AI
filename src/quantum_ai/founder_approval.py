"""Native-signed, meeting/action-scoped, single-use founder approvals.

The verifier consumes only receipts signed by the current embedded XPC broker
session key. That key rotates on host/backend session startup, so a receipt from
a prior application session cannot be replayed after restart.
"""
from __future__ import annotations

import base64
import hashlib
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .audit import AuditEventType, new_audit_event
from .policy import FounderApprovalEvidence, RESTRICTED_COMMITMENTS

MAX_RECEIPT_AGE = timedelta(minutes=5)
FUTURE_SKEW = timedelta(seconds=30)
_RECEIPT_FIELDS = {
    "approval_id", "meeting_id", "commitment_type", "action_digest",
    "founder_principal", "approved_at", "nonce", "signature",
}


class FounderApprovalReceiptError(ValueError):
    pass


def _decode_canonical_base64url(value: Any, *, expected: int) -> bytes:
    if not isinstance(value, str) or not value or "=" in value:
        raise FounderApprovalReceiptError("Receipt encoding is invalid.")
    try:
        decoded = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    except Exception:
        raise FounderApprovalReceiptError("Receipt encoding is invalid.") from None
    if len(decoded) != expected or base64.urlsafe_b64encode(decoded).decode("ascii").rstrip("=") != value:
        raise FounderApprovalReceiptError("Receipt encoding is not canonical.")
    return decoded


def canonical_approval_bytes(evidence: FounderApprovalEvidence) -> bytes:
    approved_at = evidence.approved_at
    if (
        not isinstance(approved_at, datetime)
        or approved_at.tzinfo is None
        or approved_at.utcoffset() is None
    ):
        raise FounderApprovalReceiptError("Approval timestamp must be timezone-aware.")
    timestamp = approved_at.astimezone(timezone.utc)
    if timestamp.microsecond:
        raise FounderApprovalReceiptError("Approval timestamp must use whole-second precision.")
    fields = (
        "quantum-ai-founder-approval-v1",
        evidence.approval_id,
        evidence.meeting_id,
        evidence.commitment_type,
        evidence.action_digest,
        evidence.founder_principal,
        str(int(timestamp.timestamp())),
        base64.urlsafe_b64encode(evidence.nonce).decode("ascii").rstrip("="),
    )
    if any(not isinstance(item, str) or not item or "\n" in item or "\r" in item for item in fields):
        raise FounderApprovalReceiptError("Approval receipt contains an invalid field.")
    return "\n".join(fields).encode("utf-8")


def evidence_from_receipt(payload: dict[str, Any]) -> FounderApprovalEvidence:
    if not isinstance(payload, dict) or set(payload) != _RECEIPT_FIELDS:
        raise FounderApprovalReceiptError("Approval receipt schema is invalid.")
    approval_id = payload["approval_id"]
    meeting_id = payload["meeting_id"]
    commitment_type = payload["commitment_type"]
    action_digest = payload["action_digest"]
    founder_principal = payload["founder_principal"]
    timestamp = payload["approved_at"]
    for value, maximum in (
        (approval_id, 128), (meeting_id, 256),
        (commitment_type, 80), (founder_principal, 128),
    ):
        if not isinstance(value, str) or not value.strip() or len(value) > maximum or any(ord(ch) < 0x20 for ch in value):
            raise FounderApprovalReceiptError("Approval receipt field is invalid.")
    if commitment_type not in RESTRICTED_COMMITMENTS:
        raise FounderApprovalReceiptError("Commitment type is not allowlisted.")
    if not isinstance(action_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", action_digest):
        raise FounderApprovalReceiptError("Action summary digest is invalid.")
    if isinstance(timestamp, bool) or not isinstance(timestamp, int) or timestamp < 0:
        raise FounderApprovalReceiptError("Approval timestamp is invalid.")
    return FounderApprovalEvidence(
        approval_id=approval_id,
        meeting_id=meeting_id,
        commitment_type=commitment_type,
        approved_at=datetime.fromtimestamp(timestamp, timezone.utc),
        founder_principal=founder_principal,
        action_digest=action_digest,
        nonce=_decode_canonical_base64url(payload["nonce"], expected=16),
        signature=_decode_canonical_base64url(payload["signature"], expected=64),
    )


class FounderApprovalVerifier:
    """Callable verifier injected into MeetingRuntime; it verifies and consumes receipts once."""

    def __init__(
        self,
        public_key: bytes | None,
        *,
        founder_principal: str | None = None,
        audit_ledger=None,
        delegation_id: str = "founder-approval",
        clock=time.time,
    ) -> None:
        self._key = (
            Ed25519PublicKey.from_public_bytes(public_key)
            if isinstance(public_key, bytes) and len(public_key) == 32
            else None
        )
        self._principal = founder_principal or (
            f"uid:{os.getuid()}" if hasattr(os, "getuid") else None
        )
        self._audit_ledger = audit_ledger
        self._delegation_id = delegation_id
        self._clock = clock
        self._seen: dict[str, float] = {}
        self._lock = threading.Lock()

    @classmethod
    def from_environment(cls, *, audit_ledger=None, delegation_id: str = "founder-approval"):
        encoded = os.environ.get("QUANTUM_DASHBOARD_VERIFICATION_KEY", "").strip()
        if not encoded:
            return cls(None, audit_ledger=audit_ledger, delegation_id=delegation_id)
        try:
            from .dashboard_auth import decode_public_key
            key = decode_public_key(encoded)
        except Exception:
            key = None
        return cls(key, audit_ledger=audit_ledger, delegation_id=delegation_id)

    def __call__(self, evidence: FounderApprovalEvidence) -> bool:
        if self._key is None or self._principal is None or self._audit_ledger is None:
            return False
        if not isinstance(evidence, FounderApprovalEvidence):
            return False
        if (
            not isinstance(evidence.approval_id, str)
            or not re.fullmatch(r"[0-9a-fA-F-]{36}", evidence.approval_id)
            or not isinstance(evidence.meeting_id, str)
            or not evidence.meeting_id.strip()
            or evidence.commitment_type not in RESTRICTED_COMMITMENTS
            or evidence.founder_principal != self._principal
            or not re.fullmatch(r"[0-9a-f]{64}", evidence.action_digest or "")
            or not isinstance(evidence.nonce, bytes) or len(evidence.nonce) != 16
            or not isinstance(evidence.signature, bytes) or len(evidence.signature) != 64
        ):
            return False
        now = datetime.fromtimestamp(self._clock(), timezone.utc)
        approved_at = evidence.approved_at
        if (
            not isinstance(approved_at, datetime)
            or approved_at.tzinfo is None
            or approved_at.utcoffset() is None
        ):
            return False
        age = now - approved_at.astimezone(timezone.utc)
        if age < -FUTURE_SKEW or age > MAX_RECEIPT_AGE:
            return False
        try:
            message = canonical_approval_bytes(evidence)
            self._key.verify(evidence.signature, message)
        except (InvalidSignature, FounderApprovalReceiptError, ValueError, TypeError):
            return False

        with self._lock:
            current = self._clock()
            cutoff = current - MAX_RECEIPT_AGE.total_seconds()
            self._seen = {key: stamp for key, stamp in self._seen.items() if stamp >= cutoff}
            if evidence.approval_id in self._seen:
                return False
            # Receipt consumption is accepted only after its audit event is
            # durably appended; no private action details enter the ledger.
            opaque_meeting = hashlib.sha256(evidence.meeting_id.encode("utf-8")).hexdigest()
            opaque_approval = hashlib.sha256(evidence.approval_id.encode("ascii")).hexdigest()
            try:
                recorded = self._audit_ledger.append_once(new_audit_event(
                    AuditEventType.FOUNDER_APPROVAL_CONSUMED,
                    self._delegation_id,
                    opaque_meeting,
                    "founder",
                    "founder_approval_receipt_consumed:" + opaque_approval,
                ))
                if recorded is not True:
                    return False
            except Exception:
                return False
            self._seen[evidence.approval_id] = current
            return True
