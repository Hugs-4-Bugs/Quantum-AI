#!/usr/bin/env python3
"""Import one consented Vexa Desktop local recording into a founder-private report."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import stat
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from quantum_ai.google_oauth import GoogleTokenProvider
from quantum_ai.local_capture import (
    DEFAULT_DATABASE, LocalCaptureError, build_local_capture_report,
    list_local_capture_sessions, load_local_capture_session,
)
from quantum_ai.report_export import default_report_output_path, export_report


def _load_google_delegation(event_id: str, token_provider) -> tuple[dict, dict]:
    """Reuse the exact, freshly revalidated Calendar delegation contract."""
    importer_path = Path(__file__).with_name("import-google-meet-transcript-artifact.py")
    spec = importlib.util.spec_from_file_location("quantum_ai_google_meet_artifact_import", importer_path)
    if spec is None or spec.loader is None:
        raise LocalCaptureError("The shared Google Calendar delegation verifier is unavailable.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    from quantum_ai.google_oauth import EXPECTED_GOOGLE_EMAIL
    identity = token_provider.verify_identity()
    if identity["email"].casefold() != EXPECTED_GOOGLE_EMAIL.casefold():
        raise LocalCaptureError("The connected Google account is not the approved founder identity.")
    delegation = module._delegation(event_id, "primary", token_provider.access_token)
    return identity, delegation


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    listing = sub.add_parser("list", help="List local Vexa Desktop sessions without reading audio/transcript contents")
    listing.add_argument("--database", default=str(DEFAULT_DATABASE))
    listing.add_argument("--limit", type=int, default=100)
    importer = sub.add_parser("import", help="Create a private Quantum-AI report from one completed Vexa Desktop session")
    importer.add_argument("--session-id", required=True)
    importer.add_argument("--event-id", required=True, help="Exact founder-delegated primary Google Calendar event ID")
    importer.add_argument("--database", default=str(DEFAULT_DATABASE))
    importer.add_argument("--consent-confirmed", action="store_true",
                          help="Confirm all required participant disclosure and consent was obtained")
    importer.add_argument("--output", default=None, help="Optional owner-private JSON artifact path")
    importer.add_argument("--report-format", choices=("pdf", "docx", "both", "none"), default="both")
    args = parser.parse_args()

    try:
        if args.command == "list":
            for row in list_local_capture_sessions(args.database, limit=args.limit):
                print("{} | {} | {} | {} segment(s) | {}".format(
                    row["id"], row["started_at"], row["title"],
                    row["segment_count"], "completed" if row["ended_at"] else "recording"))
            return 0

        if not args.consent_confirmed:
            print("Import blocked: disclose the local capture and obtain participant consent first.", file=sys.stderr)
            return 2

        session = load_local_capture_session(args.session_id, args.database)
        provider = GoogleTokenProvider.from_vault()
        identity, delegation = _load_google_delegation(args.event_id, provider)
        if delegation["meeting_id"] is None:
            raise LocalCaptureError("The delegated Calendar event has no valid Google Meet identity.")
        # Bind the local recording to the exact delegated Calendar occurrence.
        event_start = datetime.fromisoformat(
            delegation["starts_at"].replace("Z", "+00:00")
        ).astimezone(timezone.utc)
        event_end = datetime.fromisoformat(
            delegation["ends_at"].replace("Z", "+00:00")
        ).astimezone(timezone.utc)
        if (
            session.started_at < event_start - timedelta(minutes=15)
            or session.started_at > event_end
            or session.ended_at < event_start - timedelta(minutes=15)
            or session.ended_at > event_end + timedelta(hours=4)
        ):
            raise LocalCaptureError("The local recording does not fit the exact delegated Calendar time window.")

        report = build_local_capture_report(
            session, meeting_id=delegation["meeting_id"], meeting_title=delegation["title"]
        )
        safe_session_id = re.sub(r"[^A-Za-z0-9_-]", "_", session.id)[:100]
        if not safe_session_id or safe_session_id in {".", ".."}:
            raise LocalCaptureError("The Vexa Desktop session ID cannot be used as an artifact filename.")
        output = Path(args.output).expanduser() if args.output else (
            Path.home() / ".local/share/quantum-ai/reports/local-capture" /
            (safe_session_id + ".json")
        )
        if output.parent.is_symlink():
            raise LocalCaptureError("The JSON artifact directory must not be a symlink.")
        output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        resolved_parent = output.parent.resolve(strict=True)
        parent_info = resolved_parent.stat()
        if (
            not resolved_parent.is_dir()
            or stat.S_IMODE(parent_info.st_mode) & 0o077
            or (hasattr(os, "getuid") and parent_info.st_uid != os.getuid())
        ):
            raise LocalCaptureError("The JSON artifact directory must be owned by the current user and owner-only.")
        payload = {
            "schema_version": 1,
            "status": "LOCAL_CAPTURE_IMPORTED",
            "mode": "LOCAL_SYSTEM_AUDIO_CAPTURE",
            "source_application": "Vexa Desktop",
            "google_identity": identity["email"],
            "event_id": args.event_id,
            "calendar_id": "primary",
            "meeting_title": delegation["title"],
            "session": {
                "id": session.id, "title": session.title,
                "started_at": session.started_at.isoformat(),
                "ended_at": session.ended_at.isoformat(),
                "duration_secs": session.duration_secs,
            },
            "audio_sources": sorted({entry.source for entry in session.segments}),
            "segments": [{
                "id": entry.id, "start": entry.start, "end": entry.end,
                "text": entry.text, "language": entry.language, "source": entry.source,
            } for entry in session.segments],
            "limitations": [
                "The founder joined Google Meet manually in a normal browser; no Vexa bot joined.",
                "System audio and microphone are distinct audio sources, not verified participant identities.",
                "Every transcript speaker remains unverified.",
                "No decisions, commitments, owners or action items were inferred.",
                "The original Vexa Desktop database and WAV recordings were not modified or copied.",
            ],
        }
        try:
            fd = os.open(resolved_parent / output.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(json.dumps(payload, ensure_ascii=False, indent=2))
                handle.write("\n")
        except FileExistsError:
            raise LocalCaptureError("This local capture already has a JSON artifact; refusing to overwrite it.") from None

        report_paths = []
        if args.report_format != "none":
            formats = ("pdf", "docx") if args.report_format == "both" else (args.report_format,)
            for fmt in formats:
                destination = default_report_output_path(delegation["title"], fmt)
                report_paths.append(export_report(report, destination, fmt))

        print(f"Imported {len(session.segments)} local transcript segment(s).")
        print(f"Private JSON artifact: {output}")
        for path in report_paths:
            print(f"Founder-review {path.suffix[1:].upper()}: {path}")
        print("Source database and audio recordings were read only.")
        print("No meeting bot was launched; no email or Calendar mutation was performed.")
        print("Speaker identities remain unverified. Founder review is required.")
        return 0
    except (LocalCaptureError, RuntimeError, ValueError) as exc:
        print(f"Local capture import blocked: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"Local capture import failed ({type(exc).__name__}).", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
