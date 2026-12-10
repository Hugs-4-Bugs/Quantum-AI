"""Text-only Responses API adapter using an explicitly authorized SIWC token."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any

from .siwc import RESOURCE, REQUIRED_SCOPE, SIWCError, load_credentials, refresh_credentials

RESPONSES_URL = RESOURCE + "/responses"


class InferenceBlocked(SIWCError):
    pass


def _request_json(access_token: str, url: str) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        headers={"Authorization": "Bearer " + access_token, "Accept": "application/json"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception:
        raise InferenceBlocked("Could not retrieve the signed-in account's model catalog.") from None
    if not isinstance(data, dict):
        raise InferenceBlocked("The model catalog response was invalid.")
    return data


def list_models(client_id: str) -> list[dict[str, str]]:
    """Return only models the authenticated ChatGPT account exposes for display."""
    credentials = load_credentials(client_id)
    if int(credentials.get("expires_at", 0)) <= int(time.time()) + 60:
        credentials = refresh_credentials(client_id)
    data = _request_json(credentials["access_token"], RESOURCE + "/models")
    models = data.get("models", [])
    if not isinstance(models, list):
        raise InferenceBlocked("The model catalog did not contain a models list.")
    return [
        {"slug": str(item["slug"]), "display_name": str(item.get("display_name", item["slug"]))}
        for item in models
        if isinstance(item, dict) and item.get("visibility") == "list" and item.get("slug")
    ]


def _request_stream(access_token: str, payload: dict[str, Any]):
    request = urllib.request.Request(
        RESPONSES_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + access_token,
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        },
        method="POST",
    )
    return urllib.request.urlopen(request, timeout=90)


def generate_text(client_id: str, instructions: str, input_text: str, model: str | None = None) -> str:
    """Send text only. No audio/video, tool-search, hosted MCP, or model fallback."""
    if not instructions.strip() or not input_text.strip():
        raise ValueError("instructions and input_text must not be empty")
    credentials = load_credentials(client_id)
    if REQUIRED_SCOPE not in credentials.get("scopes", []):
        raise InferenceBlocked("ChatGPT plan-use scope is missing.")
    if int(credentials.get("expires_at", 0)) <= int(time.time()) + 60:
        credentials = refresh_credentials(client_id)
    available = list_models(client_id)
    if not available:
        raise InferenceBlocked("No Responses-compatible models are exposed to this ChatGPT account.")
    allowed_models = {item["slug"] for item in available}
    selected_model = model or available[0]["slug"]
    if selected_model not in allowed_models:
        raise InferenceBlocked("The selected model is not in this account's available model catalog.")
    payload = {
        "model": selected_model,
        "instructions": instructions,
        "input": [{"role": "user", "content": input_text}],
        "store": False,
        "stream": True,
    }
    try:
        response = _request_stream(credentials["access_token"], payload)
    except urllib.error.HTTPError as exc:
        body = exc.read(4096).decode("utf-8", errors="replace")
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            data = {}
        code = (data.get("error") or {}).get("code", "")
        if code == "subscription_sharing_user_not_eligible":
            raise InferenceBlocked("This ChatGPT account is not eligible for plan usage in this app.") from None
        if code == "subscription_sharing_usage_limit_exceeded":
            raise InferenceBlocked("ChatGPT plan usage limit reached. Pause inference; no fallback is permitted.") from None
        if exc.code in (401, 403):
            raise InferenceBlocked(f"ChatGPT plan inference denied (HTTP {exc.code}); re-check account and permission.") from None
        if exc.code == 503:
            raise InferenceBlocked("ChatGPT plan inference is temporarily unavailable.") from None
        raise InferenceBlocked(f"ChatGPT plan inference failed (HTTP {exc.code}).") from None
    output: list[str] = []
    completed = False
    with response:
        for raw_line in response:
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if not data or data == "[DONE]":
                continue
            try:
                event = json.loads(data)
            except json.JSONDecodeError:
                continue
            kind = event.get("type")
            if kind == "response.output_text.delta":
                output.append(str(event.get("delta", "")))
            elif kind in ("response.failed", "response.incomplete", "error"):
                raise InferenceBlocked("ChatGPT plan response did not complete successfully.")
            elif kind == "response.completed":
                completed = True
    if not completed:
        raise InferenceBlocked("Inference stream ended without response.completed.")
    return "".join(output)
