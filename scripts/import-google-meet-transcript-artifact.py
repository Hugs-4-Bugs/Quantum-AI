#!/usr/bin/env python3
"""Founder-invoked, read-only Google Meet post-meeting transcript artifact import."""
from __future__ import annotations

import argparse
import json
import os
import stat
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from quantum_ai.google_meet_transcript_artifacts import (
    GoogleMeetTranscriptArtifactImporter, MeetArtifactError,
)
from quantum_ai.google_oauth import GoogleTokenProvider
from quantum_ai.evidence_pipeline import MeetingEvidencePipeline
from quantum_ai.evidence_report import build_report_draft
from quantum_ai.report_export import default_report_output_path, export_report
import hashlib


def _delegation(event_id: str, calendar_id: str) -> dict:
    if not event_id or len(event_id) > 512 or calendar_id != "primary":
        raise MeetArtifactError("Import requires one exact founder-delegated primary Calendar event.")
    db_path = Path.home() / ".local/share/quantum-ai/attendance.sqlite3"
    if not db_path.is_file():
        raise MeetArtifactError("No local founder attendance-delegation record exists.")
    try:
        with sqlite3.connect(db_path) as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM attendance_intents WHERE event_id=? AND calendar_id=?",
                (event_id, calendar_id),
            ).fetchone()
    except sqlite3.Error:
        raise MeetArtifactError("The local attendance-delegation registry is unavailable.") from None
    if not row:
        raise MeetArtifactError("The exact Calendar event has not been explicitly delegated.")
    record = dict(row)
    if record["status"] not in {"queued_blocked_preflight", "queued_blocked_access"}:
        raise MeetArtifactError("The selected event has no valid retained founder delegation.")
    if not record["meet_url"] or not record["starts_at"] or not record["ends_at"]:
        raise MeetArtifactError("The delegation is missing its exact meeting URL or occurrence time.")
    if datetime.fromisoformat(record["delegated_at"].replace("Z", "+00:00")).tzinfo is None:
        raise MeetArtifactError("The delegation timestamp is invalid.")
    calendar_db = Path.home() / ".local/share/quantum-ai/calendar.sqlite3"
    if not calendar_db.is_file():
        raise MeetArtifactError("The synchronized Google Calendar event is unavailable.")
    try:
        with sqlite3.connect(calendar_db) as db:
            db.row_factory = sqlite3.Row
            event = db.execute(
                "SELECT * FROM calendar_events WHERE calendar_id=? AND event_id=?",
                (calendar_id, event_id),
            ).fetchone()
    except sqlite3.Error:
        raise MeetArtifactError("The synchronized Google Calendar registry is unavailable.") from None
    if not event or event["status"] != "confirmed":
        raise MeetArtifactError("The exact Calendar occurrence is missing or no longer confirmed.")
    from quantum_ai.vexa import parse_google_meet_url
    try:
        actual_url = "https://meet.google.com/" + parse_google_meet_url(event["meet_url"]).native_meeting_id
        delegated_url = "https://meet.google.com/" + parse_google_meet_url(record["meet_url"]).native_meeting_id
    except Exception:
        raise MeetArtifactError("The delegated Calendar meeting URL is invalid.") from None
    def instant(value):
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("timezone required")
        return parsed.astimezone(timezone.utc)
    try:
        same_occurrence = (
            instant(event["starts_at"]) == instant(record["starts_at"])
            and instant(event["ends_at"]) == instant(record["ends_at"])
        )
    except (TypeError, ValueError):
        same_occurrence = False
    if actual_url != delegated_url or not same_occurrence:
        raise MeetArtifactError("The Calendar occurrence changed after delegation; transcript import is blocked.")
    record["meeting_id"] = parse_google_meet_url(record["meet_url"]).native_meeting_id
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event-id", required=True, help="Exact Google Calendar event ID from the local attendance queue")
    parser.add_argument("--calendar-id", default="primary")
    parser.add_argument("--consent-confirmed", action="store_true",
                        help="Confirm required meeting transcript/recording consent was obtained")
    parser.add_argument("--output", default=None, help="Optional private JSON output path")
    parser.add_argument("--report-format", choices=("pdf", "docx", "both", "none"), default="both", help="Founder-only report export format(s)")
    args = parser.parse_args()
    if not args.consent_confirmed:
        print("Import blocked: explicitly confirm required meeting consent with --consent-confirmed.", file=sys.stderr)
        return 2
    try:
        delegation = _delegation(args.event_id, args.calendar_id)
        meeting_id = delegation["meeting_id"]
        provider = GoogleTokenProvider.from_vault()
        identity = provider.verify_identity()
        importer = GoogleMeetTranscriptArtifactImporter(provider.access_token)
        expected_space = "spaces/" + meeting_id
        conference_record = importer.discover_conference_record(
            expected_space=expected_space,
            expected_start=delegation["starts_at"],
            expected_end=delegation["ends_at"],
        )
        result = importer.import_conference(
            conference_record,
            expected_space=expected_space,
            expected_start=delegation["starts_at"],
            expected_end=delegation["ends_at"],
        )
    except MeetArtifactError as exc:
        print(f"Transcript import blocked: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"Transcript import failed ({type(exc).__name__}).", file=sys.stderr)
        return 2

    payload = {
        "schema_version": 1,
        "status": "POST_MEETING_ARTIFACT_IMPORTED",
        "mode": "POST_MEETING_ONLY",
        "google_identity": identity["email"],
        "event_id": args.event_id,
        "calendar_id": args.calendar_id,
        "meeting_title": delegation["title"],
        "artifact": {
            "source": result.source,
            "conference_record": result.conference_record,
            "space": result.space,
            "conference_start": result.conference_start,
            "conference_end": result.conference_end,
            "transcript_resource": result.transcript_resource,
            "imported_at": result.imported_at,
            "entries": [entry.__dict__ if hasattr(entry, "__dict__") else {
                "resource_name": entry.resource_name, "text": entry.text,
                "start_time": entry.start_time, "end_time": entry.end_time,
                "participant": entry.participant, "language_code": entry.language_code,
            } for entry in result.entries],
        },
        "limitations": [
            "Post-meeting artifact import; not live capture or real-time transcription.",
            "Participant resource labels are not speaker attribution.",
            "Founder review is required; no external sharing or automatic email.",
        ],
    }
    output = Path(args.output).expanduser() if args.output else (
        Path.home() / ".local/share/quantum-ai/reports/meet-artifacts" /
        (args.event_id.replace("/", "_")[:100] + ".json")
    )
    if output.parent.is_symlink():
        raise MeetArtifactError("Artifact output directory must not be a symlink.")
    output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        if not output.parent.is_dir() or stat.S_IMODE(output.parent.stat().st_mode) & 0o077:
            raise MeetArtifactError("Artifact output directory must have owner-only permissions.")
        descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False, indent=2))
            handle.write("\\n")
    except FileExistsError:
        raise MeetArtifactError("An artifact already exists for this event; refusing to overwrite it.") from None
    except OSError as exc:
        raise MeetArtifactError(f"Private artifact could not be written ({type(exc).__name__}).") from None
    report_paths = []
    if args.report_format != "none":
        pipeline = MeetingEvidencePipeline(meeting_id)
        pipeline.grant_consent()
        try:
            for entry in result.entries:
                participant_resource = entry.participant or "unattributed"
                speaker_id = "meet:" + hashlib.sha256(participant_resource.encode("utf-8")).hexdigest()[:24]
                pipeline.ingest(
                    segment_id=entry.resource_name,
                    speaker_id=speaker_id,
                    text=entry.text,
                    started_at=datetime.fromisoformat(entry.start_time),
                    ended_at=datetime.fromisoformat(entry.end_time),
                    final=True,
                    confidence=None,
                )
            report = build_report_draft(
                pipeline,
                meeting_title=delegation["title"],
                platform="google_meet_post_meeting_artifact",
                started_at=datetime.fromisoformat(result.conference_start),
                ended_at=datetime.fromisoformat(result.conference_end),
                ai_disclosure=(
                    "Quantum-AI did not join or record this meeting live. "
                    "This founder-invoked report was generated after the meeting "
                    "from a Google Meet transcript artifact."
                ),
            )
            formats = ("pdf", "docx") if args.report_format == "both" else (args.report_format,)
            for fmt in formats:
                destination = default_report_output_path(delegation["title"], fmt)
                report_paths.append(export_report(report, destination, fmt))
        finally:
            pipeline.close()

    print(f"Imported {len(result.entries)} transcript entries.")
    print(f"Private artifact JSON: {output}")
    for report_path in report_paths:
        print(f"Founder-review report ({report_path.suffix[1:].upper()}): {report_path}")
    print("All transcript speakers remain unverified; no decisions or action items were inferred.")
    print("No meeting was joined; no email or Calendar mutation was performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
