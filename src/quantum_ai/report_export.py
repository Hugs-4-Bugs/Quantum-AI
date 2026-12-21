"""Founder-only DOCX/PDF export for validated meeting reports."""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from .report import ActionItem, Evidence, EvidenceKind, MeetingReport


class ReportExportError(RuntimeError):
    pass

def default_report_output_path(
    meeting_title: str, file_format: str, *, directory: str | Path | None = None,
) -> Path:
    """Create a private default destination for reports indexed by the dashboard."""
    import re
    import stat

    fmt = file_format.lower() if isinstance(file_format, str) else ""
    if fmt not in {"docx", "pdf", "json"}:
        raise ReportExportError("Choose report format docx, pdf or json.")
    if not isinstance(meeting_title, str) or not meeting_title.strip():
        raise ReportExportError("Meeting title is required for the report filename.")
    if directory is not None:
        root = Path(directory).expanduser()
    else:
        from .storage import reports_dir
        root = reports_dir()
    try:
        if root.is_symlink():
            raise ReportExportError("Report directory must not be a symlink.")
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Resolve for validation, but retain the caller's lexical path. On macOS,
        # temporary directories commonly live under /var while resolve() returns
        # /private/var; returning the resolved spelling breaks stable configured paths.
        resolved_root = root.resolve(strict=True)
        if not resolved_root.is_dir() or stat.S_IMODE(resolved_root.stat().st_mode) & 0o077:
            raise ReportExportError("Report directory must be a private directory with owner-only permissions.")
    except ReportExportError:
        raise
    except OSError:
        raise ReportExportError("Private report directory could not be created or inspected.") from None
    slug = re.sub(r"[^a-z0-9]+", "-", meeting_title.lower()).strip("-")[:60] or "meeting"
    timestamp = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%f%z")
    return root / f"{timestamp}-{slug}.{fmt}"



def report_from_dict(data: dict[str, Any]) -> MeetingReport:
    """Validate a bounded, explicit JSON report payload before rendering."""
    allowed = {
        "meeting_title", "platform", "started_at", "ended_at", "ai_disclosure",
        "consent_status", "participants", "summary", "decisions", "action_items",
        "risks", "open_questions", "transcript_limitations", "evidence_register",
        "review_status", "review_history", "participant_context", "platform_roster",
    }
    required = {"meeting_title", "platform", "started_at", "ended_at", "ai_disclosure", "consent_status"}
    if not isinstance(data, dict) or required - set(data) or set(data) - allowed:
        raise ReportExportError("Report JSON has missing or unexpected fields.")
    def text_field(value: Any, label: str, *, max_length: int = 4000) -> str:
        if not isinstance(value, str) or not value.strip() or len(value) > max_length:
            raise ReportExportError(f"{label} must be a non-empty string of at most {max_length} characters.")
        return value.strip()
    def text_list(value: Any, label: str) -> tuple[str, ...]:
        if value is None:
            return ()
        if not isinstance(value, list) or len(value) > 500:
            raise ReportExportError(f"{label} must be a list with at most 500 entries.")
        return tuple(text_field(item, label, max_length=4000) for item in value)
    def timestamp(value: Any, label: str) -> datetime:
        try:
            parsed = datetime.fromisoformat(text_field(value, label, max_length=64).replace("Z", "+00:00"))
        except ValueError:
            raise ReportExportError(f"{label} must be an ISO-8601 timestamp.") from None
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ReportExportError(f"{label} must include a timezone.")
        return parsed
    decisions_raw = data.get("decisions", [])
    actions_raw = data.get("action_items", [])
    if not isinstance(decisions_raw, list) or len(decisions_raw) > 500:
        raise ReportExportError("decisions must be a list with at most 500 entries.")
    if not isinstance(actions_raw, list) or len(actions_raw) > 500:
        raise ReportExportError("action_items must be a list with at most 500 entries.")
    decisions = []
    for item in decisions_raw:
        if not isinstance(item, dict) or set(item) - {"source_ref", "statement", "confidence", "kind", "speaker", "verified_by_founder"} or not {"source_ref", "statement"}.issubset(item):
            raise ReportExportError("Each decision must contain source_ref and statement with bounded optional evidence fields.")
        try:
            kind = EvidenceKind(item.get("kind", "decision"))
        except (TypeError, ValueError):
            raise ReportExportError("Decision evidence kind is invalid.") from None
        if kind is not EvidenceKind.DECISION:
            raise ReportExportError("Each item in decisions must have kind 'decision'.")
        verified = item.get("verified_by_founder", False)
        if not isinstance(verified, bool):
            raise ReportExportError("verified_by_founder must be boolean.")
        decisions.append(Evidence(
            source_ref=text_field(item["source_ref"], "decision.source_ref", max_length=500),
            statement=text_field(item["statement"], "decision.statement"),
            confidence=text_field(item.get("confidence", "unverified"), "decision.confidence", max_length=100),
            kind=kind,
            speaker=text_field(item.get("speaker", "Unverified speaker"), "decision.speaker", max_length=120),
            verified_by_founder=verified,
        ))
    register_raw = data.get("evidence_register", [])
    if not isinstance(register_raw, list) or len(register_raw) > 5000:
        raise ReportExportError("evidence_register must be a list with at most 5000 entries.")
    register = []
    seen_refs = set()
    for item in register_raw:
        if not isinstance(item, dict) or set(item) - {"source_ref", "statement", "confidence", "kind", "speaker", "verified_by_founder"} or not {"source_ref", "statement", "kind"}.issubset(item):
            raise ReportExportError("Each evidence register item requires source_ref, statement and kind.")
        source_ref = text_field(item["source_ref"], "evidence.source_ref", max_length=500)
        if source_ref in seen_refs:
            raise ReportExportError("Evidence source references must be unique.")
        seen_refs.add(source_ref)
        try:
            kind = EvidenceKind(item["kind"])
        except (TypeError, ValueError):
            raise ReportExportError("Evidence kind is invalid.") from None
        verified = item.get("verified_by_founder", False)
        if not isinstance(verified, bool):
            raise ReportExportError("verified_by_founder must be boolean.")
        register.append(Evidence(
            source_ref=source_ref,
            statement=text_field(item["statement"], "evidence.statement"),
            confidence=text_field(item.get("confidence", "unverified"), "evidence.confidence", max_length=100),
            kind=kind,
            speaker=text_field(item.get("speaker", "Unverified speaker"), "evidence.speaker", max_length=120),
            verified_by_founder=verified,
        ))
    review_status = text_field(data.get("review_status", "PENDING_FOUNDER_REVIEW"), "review_status", max_length=64)
    if review_status not in {"PENDING_FOUNDER_REVIEW", "FOUNDER_REVIEWED"}:
        raise ReportExportError("review_status is invalid.")
    review_history = text_list(data.get("review_history", []), "review_history")
    actions = []
    for item in actions_raw:
        if not isinstance(item, dict) or set(item) - {"description", "owner", "due_date", "status"} or "description" not in item:
            raise ReportExportError("Each action item must contain description and optional owner, due_date, status.")
        actions.append(ActionItem(
            description=text_field(item["description"], "action.description"),
            owner=text_field(item.get("owner", "Unassigned"), "action.owner", max_length=500),
            due_date=text_field(item.get("due_date", "Not specified"), "action.due_date", max_length=200),
            status=text_field(item.get("status", "Open"), "action.status", max_length=100),
        ))
    started = timestamp(data["started_at"], "started_at")
    ended = timestamp(data["ended_at"], "ended_at")
    if ended < started:
        raise ReportExportError("ended_at must not be earlier than started_at.")
    return MeetingReport(
        meeting_title=text_field(data["meeting_title"], "meeting_title", max_length=500),
        platform=text_field(data["platform"], "platform", max_length=100),
        started_at=started,
        ended_at=ended,
        ai_disclosure=text_field(data["ai_disclosure"], "ai_disclosure"),
        consent_status=text_field(data["consent_status"], "consent_status", max_length=500),
        participants=text_list(data.get("participants", []), "participants"),
        summary=text_list(data.get("summary", []), "summary"),
        decisions=tuple(decisions),
        action_items=tuple(actions),
        risks=text_list(data.get("risks", []), "risks"),
        open_questions=text_list(data.get("open_questions", []), "open_questions"),
        transcript_limitations=text_list(data.get("transcript_limitations", []), "transcript_limitations"),
        evidence_register=tuple(register),
        review_status=review_status,
        review_history=review_history,
        participant_context=validated_context(data.get("participant_context", [])),
        platform_roster=validated_roster(data.get("platform_roster", [])),
    )


def validated_context(value: Any) -> tuple[dict[str, str], ...]:
    if not isinstance(value, list) or len(value) > 500:
        raise ReportExportError("participant_context must be a list with at most 500 entries.")
    result = []
    for item in value:
        if not isinstance(item, dict) or set(item) != {
            "speaker_id", "display_label", "participant_resource_id", "attribution_basis",
        }:
            raise ReportExportError("Each participant_context entry has an invalid schema.")
        entry = {}
        for key in (
            "speaker_id", "display_label", "participant_resource_id", "attribution_basis",
        ):
            field_value = item[key]
            if not isinstance(field_value, str) or not field_value.strip() or len(field_value) > 500:
                raise ReportExportError("participant_context." + key + " is invalid.")
            entry[key] = field_value.strip()
        result.append(entry)
    return tuple(result)


def validated_roster(value: Any) -> tuple[dict[str, str | bool | None], ...]:
    if not isinstance(value, list) or len(value) > 500:
        raise ReportExportError("platform_roster must be a list with at most 500 entries.")
    allowed_roster_fields = {
        "participant_resource_name", "display_label", "identity_kind",
        "identity_verified", "google_user_resource_id",
        "signed_in_user_resource_present", "speaker_attribution_confirmed",
        "attribution_basis",
    }
    result = []
    for item in value:
        if not isinstance(item, dict) or set(item) - allowed_roster_fields:
            raise ReportExportError("A platform_roster entry has an unexpected field.")
        if not {"display_label", "identity_kind"}.issubset(item):
            raise ReportExportError("A platform_roster entry requires display_label and identity_kind.")
        if not any(key in item for key in ("identity_verified", "signed_in_user_resource_present")):
            raise ReportExportError("A platform_roster entry requires an explicit identity-presence flag.")
        entry: dict[str, str | bool | None] = {}
        for key, field_value in item.items():
            if key in {"identity_verified", "signed_in_user_resource_present", "speaker_attribution_confirmed"}:
                if not isinstance(field_value, bool):
                    raise ReportExportError("A platform_roster identity flag must be boolean.")
                entry[key] = field_value
            elif field_value is None or isinstance(field_value, str) and len(field_value) <= 500:
                entry[key] = field_value
            else:
                raise ReportExportError("A platform_roster field has an invalid value.")
        if not entry["display_label"] or not str(entry["display_label"]).strip():
            raise ReportExportError("A platform_roster display_label is required.")
        if not entry["identity_kind"] or not str(entry["identity_kind"]).strip():
            raise ReportExportError("A platform_roster identity_kind is required.")
        result.append(entry)
    return tuple(result)


def report_to_dict(report: MeetingReport) -> dict[str, Any]:
    """Serialize the validated founder-review report without dropping provenance."""
    if not isinstance(report, MeetingReport):
        raise ReportExportError("A MeetingReport is required.")
    def evidence(item: Evidence) -> dict[str, Any]:
        return {
            "source_ref": item.source_ref, "statement": item.statement,
            "confidence": item.confidence, "kind": item.kind.value,
            "speaker": item.speaker, "verified_by_founder": item.verified_by_founder,
        }
    # Every decision shown in the rendered report must also appear in the
    # founder-review register. Older report producers may have populated the
    # decisions projection without duplicating those rows in evidence_register.
    register_by_ref = {item.source_ref: item for item in report.evidence_register}
    if len(register_by_ref) != len(report.evidence_register):
        raise ReportExportError("Evidence register contains duplicate source references.")
    for item in report.decisions:
        existing = register_by_ref.get(item.source_ref)
        if existing is not None and existing != item:
            raise ReportExportError("Decision and evidence-register rows disagree for the same source reference.")
        register_by_ref[item.source_ref] = item
    complete_register = tuple(register_by_ref.values())
    return {
        "meeting_title": report.meeting_title,
        "platform": report.platform,
        "started_at": report.started_at.isoformat(),
        "ended_at": report.ended_at.isoformat(),
        "ai_disclosure": report.ai_disclosure,
        "consent_status": report.consent_status,
        "participants": list(report.participants),
        "participant_context": [dict(item) for item in report.participant_context],
        "platform_roster": [dict(item) for item in report.platform_roster],
        "summary": list(report.summary),
        "decisions": [evidence(item) for item in report.decisions],
        "action_items": [
            {
                "description": item.description, "owner": item.owner,
                "due_date": item.due_date, "status": item.status,
            }
            for item in report.action_items
        ],
        "risks": list(report.risks),
        "open_questions": list(report.open_questions),
        "transcript_limitations": list(report.transcript_limitations),
        "evidence_register": [evidence(item) for item in complete_register],
        "review_status": (
            "FOUNDER_REVIEWED"
            if report.review_status == "FOUNDER_REVIEWED"
            and all(item.verified_by_founder for item in complete_register)
            else "PENDING_FOUNDER_REVIEW"
        ),
        "review_history": list(report.review_history),
    }


def correct_report_json_dict(
    data: dict[str, Any], *, source_ref: str, replacement: str | None,
    kind: str | None, founder_note: str,
) -> dict[str, Any]:
    """Validate and return a founder-corrected JSON payload without altering the input."""
    report = report_from_dict(data)
    from .report import correct_report_evidence
    try:
        corrected = correct_report_evidence(
            report, source_ref=source_ref, replacement=replacement, kind=kind,
            founder_note=founder_note,
        )
    except (TypeError, ValueError) as exc:
        raise ReportExportError(str(exc)) from None
    def evidence_dict(item):
        return {
            "source_ref": item.source_ref, "statement": item.statement,
            "confidence": item.confidence, "kind": item.kind.value,
            "speaker": item.speaker, "verified_by_founder": item.verified_by_founder,
        }
    result = dict(data)
    result["evidence_register"] = [evidence_dict(item) for item in corrected.evidence_register]
    result["decisions"] = [evidence_dict(item) for item in corrected.decisions]
    result["open_questions"] = list(corrected.open_questions)
    # Keep derived text projections in sync with evidence corrections; otherwise
    # the original transcript wording survives in Markdown/DOCX/PDF exports.
    result["summary"] = list(corrected.summary)
    result["review_status"] = corrected.review_status
    result["review_history"] = list(corrected.review_history)
    return result


def save_report_json(data: dict[str, Any], output_path: str | Path) -> Path:
    """Write a private structured founder-review report without overwriting existing files."""
    return _save_private_report_json(data, output_path)


def save_corrected_report_json(data: dict[str, Any], output_path: str | Path) -> Path:
    """Write a validated founder-corrected report as a new private file."""
    return _save_private_report_json(data, output_path)


def _save_private_report_json(data: dict[str, Any], output_path: str | Path) -> Path:
    """Validate and save a new owner-private JSON file; never overwrite."""
    import stat

    report_from_dict(data)
    output = Path(output_path).expanduser()
    parent = output.parent
    try:
        if not parent.exists() or not parent.is_dir():
            raise ReportExportError("Correction output directory must exist.")
        for ancestor in (parent, *parent.parents):
            if not ancestor.is_symlink():
                continue
            # macOS exposes temporary/home filesystem paths through these
            # root-level aliases (for example /var -> /private/var). They are
            # OS-owned canonical aliases, not user-controlled path components.
            is_macos_system_alias = (
                ancestor.parent == Path("/")
                and ancestor.name in {"var", "tmp", "etc"}
                and ancestor.resolve(strict=True) == Path("/private") / ancestor.name
            )
            if not is_macos_system_alias:
                raise ReportExportError("Correction output path must not contain symlinked directories.")
        resolved_parent = parent.resolve(strict=True)
        parent_info = resolved_parent.stat()
        mode = stat.S_IMODE(parent_info.st_mode)
        if mode & 0o077:
            raise ReportExportError("Correction output directory must have owner-only permissions.")
        if hasattr(os, "getuid") and parent_info.st_uid != os.getuid():
            raise ReportExportError("Correction output directory must be owned by the current user.")
        if output.is_symlink():
            raise ReportExportError("Correction output must not be a symlink.")
        payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        if len(payload) > 1_000_000:
            raise ReportExportError("Corrected report JSON exceeds the 1 MB safety limit.")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        fd = os.open(output, flags, 0o600)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(output, 0o600)
        except Exception:
            output.unlink(missing_ok=True)
            raise
        return output
    except FileExistsError:
        raise ReportExportError("Correction output already exists; choose a new filename. Nothing was overwritten.") from None
    except ReportExportError:
        raise
    except OSError as exc:
        raise ReportExportError(f"Corrected report could not be saved ({type(exc).__name__}).") from None


def load_report_json(path: str | Path) -> MeetingReport:
    source = Path(path)
    try:
        if source.stat().st_size > 1_000_000:
            raise ReportExportError("Report JSON exceeds the 1 MB safety limit.")
        payload = json.loads(source.read_text(encoding="utf-8"))
    except ReportExportError:
        raise
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        raise ReportExportError("Report JSON could not be read or parsed.") from None
    return report_from_dict(payload)


def _sections(report: MeetingReport) -> list[tuple[str, list[str]]]:
    decisions = [
        f"{item.statement} (source: {item.source_ref}; confidence: {item.confidence})"
        for item in report.decisions
    ]
    actions = [
        f"{item.description} — Owner: {item.owner}; Due: {item.due_date}; Status: {item.status}"
        for item in report.action_items
    ]
    verified_participants = [
        f"{item.get('display_label', 'Unverified speaker')} — participant resource: "
        f"{item.get('participant_resource_id', 'unknown')}; attribution basis: "
        f"{item.get('attribution_basis', 'unverified')}"
        for item in report.participant_context
    ]
    platform_roster = [
        f"{item.get('display_label', 'Unknown participant')} — kind: {item.get('identity_kind', 'unknown')}; "
        f"signed-in Google user resource present: {'yes' if item.get('identity_verified') is True else 'no'}"
        for item in report.platform_roster
    ]
    evidence_register = [
        f"[{item.kind.value}] {item.statement} (source: {item.source_ref}; "
        f"speaker: {item.speaker}; confidence: {item.confidence}; "
        f"founder-confirmed: {'yes' if item.verified_by_founder else 'no'})"
        for item in report.evidence_register
    ]
    review_history = list(report.review_history)
    return [
        ("Founder review status", [report.review_status]),
        ("Participants", list(report.participants)),
        ("Verified participant context", verified_participants),
        ("Google Meet participant roster (platform display labels; not speaker attribution)", platform_roster),
        ("Classified evidence register", evidence_register),
        ("Executive summary", list(report.summary)),
        ("Decisions and evidence", decisions),
        ("Action items", actions),
        ("Risks", list(report.risks)),
        ("Open questions", list(report.open_questions)),
        ("Founder correction history", review_history),
        ("Transcript limitations", list(report.transcript_limitations)),
    ]


def export_report(report: MeetingReport, output_path: str | Path, file_format: str) -> Path:
    """Create a new private file atomically; never overwrite an existing report."""
    output = Path(output_path).expanduser()
    fmt = file_format.lower()
    if fmt not in {"docx", "pdf"} or output.suffix.lower() != "." + fmt:
        raise ReportExportError("Choose format docx or pdf and use the matching file extension.")
    if not output.parent.exists() or not output.parent.is_dir():
        raise ReportExportError("Output directory must already exist.")
    temporary_path: Path | None = None
    try:
        fd, temp_name = tempfile.mkstemp(prefix=".quantum-ai-report-", suffix="." + fmt, dir=output.parent)
        os.close(fd)
        temporary_path = Path(temp_name)
        os.chmod(temporary_path, 0o600)
        if fmt == "docx":
            _write_docx(report, temporary_path)
        else:
            _write_pdf(report, temporary_path)
        os.chmod(temporary_path, 0o600)
        # Hard-link creation is atomic and fails rather than replacing an existing file.
        os.link(temporary_path, output)
        return output
    except FileExistsError:
        raise ReportExportError("Output file already exists; choose a new filename. Nothing was overwritten.") from None
    except ImportError:
        raise ReportExportError(f"Optional {fmt.upper()} dependency is missing. Install quantum-ai[reports].") from None
    except ReportExportError:
        raise
    except Exception as exc:
        raise ReportExportError(f"Could not create {fmt.upper()} report ({type(exc).__name__}).") from None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _write_docx(report: MeetingReport, path: Path) -> None:
    from docx import Document
    document = Document()
    document.add_heading("Meeting report", 0)
    document.add_paragraph("FOUNDER-ONLY — review and redact before sharing externally.")
    document.add_heading(report.meeting_title, level=1)
    for label, value in (
        ("Platform", report.platform),
        ("Start", report.started_at.isoformat()),
        ("End", report.ended_at.isoformat()),
        ("AI disclosure", report.ai_disclosure),
        ("Consent", report.consent_status),
    ):
        document.add_paragraph(f"{label}: {value}")
    for heading, items in _sections(report):
        document.add_heading(heading, level=2)
        if not items:
            document.add_paragraph("None recorded.")
        else:
            for item in items:
                document.add_paragraph(item, style="List Bullet")
    document.add_paragraph("Generated from available meeting evidence. Unverified statements are not confirmed commitments.")
    document.save(path)


def _write_pdf(report: MeetingReport, path: Path) -> None:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem
    from xml.sax.saxutils import escape

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ReportTitle", parent=styles["Title"], alignment=TA_CENTER, spaceAfter=10))
    styles.add(ParagraphStyle(name="Confidential", parent=styles["Normal"], textColor=colors.darkred, fontSize=9, spaceAfter=12))
    story = [
        Paragraph("Meeting report", styles["ReportTitle"]),
        Paragraph("FOUNDER-ONLY — review and redact before sharing externally.", styles["Confidential"]),
        Paragraph(escape(report.meeting_title), styles["Heading1"]),
    ]
    for label, value in (
        ("Platform", report.platform),
        ("Start", report.started_at.isoformat()),
        ("End", report.ended_at.isoformat()),
        ("AI disclosure", report.ai_disclosure),
        ("Consent", report.consent_status),
    ):
        story.append(Paragraph(f"<b>{escape(label)}:</b> {escape(value)}", styles["BodyText"]))
    story.append(Spacer(1, 5 * mm))
    for heading, items in _sections(report):
        story.append(Paragraph(escape(heading), styles["Heading2"]))
        if not items:
            story.append(Paragraph("None recorded.", styles["BodyText"]))
        else:
            story.append(ListFlowable(
                [ListItem(Paragraph(escape(item), styles["BodyText"])) for item in items],
                bulletType="bullet", leftIndent=14,
            ))
        story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("Generated from available meeting evidence. Unverified statements are not confirmed commitments.", styles["Italic"]))
    document = SimpleDocTemplate(str(path), pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm, topMargin=18 * mm, bottomMargin=18 * mm)
    document.build(story)
