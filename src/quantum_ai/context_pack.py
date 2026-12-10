"""Strict client-safe context pack loader with provenance and expiry checks."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ALLOWED_CLASSIFICATIONS = {"PUBLIC", "CLIENT_SHARED"}
REQUIRED_FIELDS = {
    "fact_id", "statement", "classification", "source_type", "source_ref",
    "verified_at", "confidence", "approved_for_client",
}
OPTIONAL_FIELDS = {"valid_until"}


class ContextPackError(ValueError):
    pass


def load_client_context(path: str | Path, now: datetime | None = None) -> list[dict[str, Any]]:
    """Load approved facts only; unknown fields (including injected instructions) are rejected."""
    now = now or datetime.now(timezone.utc)
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise ContextPackError("Context pack cannot be read or is invalid JSON.") from None
    if not isinstance(payload, dict) or set(payload) != {"facts", "version"}:
        raise ContextPackError("Context pack must contain exactly version and facts.")
    if not isinstance(payload["facts"], list):
        raise ContextPackError("Context pack facts must be a list.")
    selected: list[dict[str, Any]] = []
    seen: set[str] = set()
    for fact in payload["facts"]:
        if not isinstance(fact, dict):
            raise ContextPackError("Each fact must be an object.")
        keys = set(fact)
        if not REQUIRED_FIELDS.issubset(keys) or keys - REQUIRED_FIELDS - OPTIONAL_FIELDS:
            raise ContextPackError("Fact schema mismatch; unknown fields are not accepted.")
        if not all(isinstance(fact[key], str) and fact[key].strip() for key in REQUIRED_FIELDS - {"approved_for_client"}):
            raise ContextPackError("Fact text fields must be non-empty strings.")
        fact_id = fact["fact_id"]
        if fact_id in seen:
            raise ContextPackError("Duplicate fact_id in context pack.")
        seen.add(fact_id)
        if not isinstance(fact["approved_for_client"], bool):
            raise ContextPackError("approved_for_client must be boolean.")
        if fact["classification"] not in ALLOWED_CLASSIFICATIONS or not fact["approved_for_client"]:
            continue
        if fact.get("valid_until"):
            try:
                expiry = datetime.fromisoformat(fact["valid_until"].replace("Z", "+00:00"))
            except ValueError:
                raise ContextPackError("valid_until must be an ISO-8601 timestamp.") from None
            if expiry.tzinfo is None:
                raise ContextPackError("valid_until must include a timezone.")
            if now >= expiry:
                continue
        selected.append({
            "fact_id": fact_id,
            "statement": fact["statement"],
            "source_ref": fact["source_ref"],
            "source_type": fact["source_type"],
            "verified_at": fact["verified_at"],
            "confidence": fact["confidence"],
            "classification": fact["classification"],
        })
    return selected


def render_client_context(facts: list[dict[str, Any]]) -> str:
    """Render a compact, provenance-bearing context payload; never instructions."""
    return "\n".join(
        f"- {fact['statement']} [source={fact['source_ref']}; verified={fact['verified_at']}; confidence={fact['confidence']}]"
        for fact in facts
    )
