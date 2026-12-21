"""Founder-operated, consent-gated capture-only CLI workflow."""
from __future__ import annotations

import os
import time
import uuid
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Callable

DISCLOSURE = (
    "I am Quantum-AI, an AI representative of Paragonel Technologies, authorized by the founder. "
    "I am joining only to capture a transcript for a founder-reviewed meeting report. Audio recording is disabled. "
    "The transcript is processed by our self-hosted transcription service and stored by that service according to its local retention configuration. "
    "I will not speak, make decisions, or make commitments."
)


class CaptureCommandError(RuntimeError):
    pass


def parse_aware_datetime(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        raise CaptureCommandError(
            "Meeting start must be ISO-8601 with an explicit timezone."
        ) from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise CaptureCommandError(
            "Meeting start must include an explicit timezone offset."
        )
    return parsed



def confirm_unverified_speakers(
    pipeline,
    participants,
    *,
    authenticated_google_subject: str,
    authenticated_google_email: str,
    registry,
    confirm: Callable[[str], str],
    write: Callable[[str], None],
    prompted: set[str],
) -> int:
    """Bind a cluster only to a signed-in roster entry for the approved Google identity.

    The founder must still personally recognize the speaker. A display label alone
    is never sufficient; anonymous, phone and other signed-in users are excluded.
    """
    from .speaker_attribution import AttributionBasis

    if not isinstance(authenticated_google_subject, str) or not authenticated_google_subject.strip():
        write("Speaker confirmation unavailable: authenticated Google subject is missing.")
        return 0
    if not isinstance(authenticated_google_email, str) or not authenticated_google_email.strip():
        write("Speaker confirmation unavailable: authenticated Google email is missing.")
        return 0

    candidates = [
        item for item in participants
        if isinstance(item, dict)
        and item.get("identity_kind") == "signed_in_user"
        and item.get("identity_verified") is True
        and item.get("google_user_resource_id") == "users/" + authenticated_google_subject.strip()
        and isinstance(item.get("participant_resource_name"), str)
        and item["participant_resource_name"].strip()
        and isinstance(item.get("display_label"), str)
        and item["display_label"].strip()
    ]
    if not candidates:
        write(
            "No authenticated roster participant is bound to the approved Google subject; "
            "speaker clusters remain unverified. Email/display labels are not identity proof."
        )
        return 0
    if len(candidates) > 1:
        write(
            "Multiple roster entries claim the same authenticated Google identity; "
            "speaker confirmation is disabled as ambiguous."
        )
        return 0
    mapped = 0
    for evidence in pipeline.evidence_index():
        speaker_id = evidence.speaker_id
        if evidence.speaker_label != "Unverified speaker" or speaker_id in prompted:
            continue
        prompted.add(speaker_id)
        write("Unverified diarization cluster detected: " + speaker_id)
        participant = candidates[0]
        write(
            f"Authenticated Google participant: {participant['display_label']} "
            f"({participant['participant_resource_name']})"
        )
        answer = confirm(
            "If you personally recognize this speaker as the authenticated Google account " +
            f"{authenticated_google_email.strip()}, type YES 1 to confirm; "
            "press Enter to leave the speaker unverified: "
        )
        import re
        match = re.fullmatch(r"YES\s+([1-9][0-9]*)", answer.strip(), flags=re.IGNORECASE) if isinstance(answer, str) else None
        if not match or int(match.group(1)) > len(candidates):
            write("Speaker remains Unverified speaker.")
            continue
        identity = registry.confirm(
            speaker_id=speaker_id,
            participant_resource_id=participant["participant_resource_name"],
            display_label=participant["display_label"],
            basis=AttributionBasis.FOUNDER_LIVE_CONFIRMATION,
            confirmed_by="founder_operator",
        )
        pipeline.map_verified_speaker(identity)
        write("Founder-confirmed speaker identity applied to transcript evidence: " + participant["display_label"])
        mapped += 1
    return mapped


def run_capture_command(
    *,
    meeting_url: str,
    meeting_title: str,
    meeting_started_at: str,
    duration_minutes: int,
    poll_interval_seconds: int,
    output_path: str,
    file_format: str,
    transcript_startup_timeout_seconds: int = 120,
    confirm: Callable[[str], str] = input,
    write: Callable[[str], None] = print,
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> str:
    """Capture one consented meeting; require the first final transcript segment.

    Infrastructure and authenticated API checks happen before disclosure. The bot
    is stopped and no report is produced when no final transcript arrives during
    the bounded startup window.
    """
    from .evidence_pipeline import MeetingEvidencePipeline
    from .meeting_runtime import MeetingRuntime, ConsentState
    from .meeting_supervisor import MeetingCaptureSupervisor, MeetingCaptureError
    from .policy import Delegation, MeetingMode, RuntimeReadiness
    from .vexa import VexaClient, parse_google_meet_url, load_local_vexa_key
    from .audit_ledger import AppendOnlyAuditLedger
    from .founder_approval import FounderApprovalVerifier
    from .vexa_compose_stt_preflight import VexaComposeSTTPreflightError, verify_compose_stt_route
    from .vexa_compose_preflight import VexaComposePreflightError, verify_authenticated_vexa_runtime

    if not meeting_title.strip() or len(meeting_title) > 500:
        raise CaptureCommandError("Meeting title must contain 1-500 characters.")
    if not 1 <= duration_minutes <= 240:
        raise CaptureCommandError("Capture duration must be between 1 and 240 minutes.")
    if not 1 <= poll_interval_seconds <= 15:
        raise CaptureCommandError("Poll interval must be between 1 and 15 seconds.")
    if not 10 <= transcript_startup_timeout_seconds <= 600:
        raise CaptureCommandError(
            "Transcript startup timeout must be between 10 and 600 seconds."
        )
    if file_format not in ("docx", "pdf"):
        raise CaptureCommandError("Report format must be docx or pdf.")

    started = parse_aware_datetime(meeting_started_at)
    now = clock()
    if now.tzinfo is None or now.utcoffset() is None:
        raise CaptureCommandError("System clock must be timezone-aware.")
    if started > now + timedelta(minutes=5) or now - started > timedelta(hours=8):
        raise CaptureCommandError(
            "Meeting start must be within the last 8 hours and not in the future."
        )
    ref = parse_google_meet_url(meeting_url)

    # Verify the pinned authenticated Compose runtime, its signed Google identity
    # receipt and the local Whisper route before disclosure or any POST /bots request.
    vexa_dir = os.environ.get(
        "QUANTUM_VEXA_COMPOSE_DIR",
        str(Path.home() / ".local/share/quantum-ai/vexa-compose-v0.12.28"),
    )
    try:
        authenticated_runtime = verify_authenticated_vexa_runtime(vexa_dir)
    except VexaComposePreflightError as exc:
        raise CaptureCommandError(
            "Authenticated Vexa Compose identity preflight failed: " + str(exc)
        ) from None
    try:
        stt_status = verify_compose_stt_route(vexa_dir)
    except VexaComposeSTTPreflightError as exc:
        raise CaptureCommandError(f"Local STT preflight failed: {exc}") from None

    base_url = os.environ.get(
        "QUANTUM_VEXA_BASE_URL", "http://127.0.0.1:18056"
    ).strip()
    try:
        client = VexaClient(
            base_url,
            load_local_vexa_key(),
            authenticated_identity=authenticated_runtime.identity,
        )
        client.verify_authentication()
    except Exception as exc:
        raise CaptureCommandError(
            f"Local Vexa API authentication failed ({type(exc).__name__})."
        ) from None

    write(
        "Local Vexa -> STT route verified: {} ({})".format(
            stt_status['endpoint'], stt_status['network']
        )
    )
    write("Local Vexa API authentication: verified.")
    write("Authenticated Vexa Compose services: " + ", ".join(authenticated_runtime.compose.running_services) + ".")
    write("Founder Google browser identity: Keychain-signed receipt and current OAuth identity verified.")
    write("Read this disclosure aloud to every participant before continuing:")
    write(DISCLOSURE)
    write(
        "Verify Vexa transcription is local/self-hosted and zero-cost; "
        "obtain explicit consent from every required participant."
    )
    if confirm(
        "Type YES only after disclosure, consent, and local zero-cost transcription are confirmed: "
    ).strip() != "YES":
        raise CaptureCommandError(
            "Capture cancelled; explicit operator confirmation was not supplied."
        )

    delegation = Delegation(
        "capture-" + uuid.uuid4().hex,
        ref.native_meeting_id,
        "google_meet",
        MeetingMode.CAPTURE_ONLY,
        now,
        now + timedelta(minutes=duration_minutes + 5),
        "founder",
        "capture-only-no-inference-no-speech",
    )
    if "QUANTUM_AUDIT_PATH" in os.environ:
        audit_path = os.environ["QUANTUM_AUDIT_PATH"]
    else:
        from .storage import data_path
        audit_path = str(data_path("audit.jsonl"))
    audit_ledger = AppendOnlyAuditLedger(audit_path)
    approval_verifier = FounderApprovalVerifier.from_environment(
        audit_ledger=audit_ledger,
        delegation_id=delegation.delegation_id,
    )
    runtime = MeetingRuntime(
        delegation,
        founder_approval_verifier=approval_verifier,
    )
    runtime.begin_disclosure()
    runtime.disclosure_delivered()
    runtime.record_consent(ConsentState.GRANTED)
    snapshot = runtime.snapshot()
    readiness = RuntimeReadiness(
        platform_supported=(ref.platform == "google_meet"),
        ai_disclosure_delivered=any(
            event.event_type == "disclosure_delivered" for event in snapshot.events
        ),
        consent_granted=(snapshot.consent is ConsentState.GRANTED),
        consent_not_withdrawn=(
            snapshot.consent is ConsentState.GRANTED and snapshot.capture_enabled
        ),
        go_inference_authorized=False,
        media_routes_approved=False,
        cost_within_limit=True,
    )

    pipeline = MeetingEvidencePipeline(ref.native_meeting_id)
    pipeline.grant_consent()
    from .speaker_attribution import SpeakerAttributionRegistry
    speaker_registry = SpeakerAttributionRegistry()
    prompted_speakers: set[str] = set()
    supervisor = MeetingCaptureSupervisor(
        client=client,
        runtime=runtime,
        pipeline=pipeline,
        meeting_url=meeting_url,
        meeting_started_at=started,
        audit_ledger=audit_ledger,
        delegation_id=delegation.delegation_id,
    )

    first_segment_received = False
    roster_store = None
    try:
        supervisor.start(delegation, readiness)
        roster_state = {"reader": None, "participants": (), "polls": 0, "confirmed_resources": set()}
        try:
            from .meeting_roster import MeetingRosterReader, MeetingRosterError
            roster_state["reader"] = MeetingRosterReader.from_vault(
                meeting_url,
                expected_google_subject=authenticated_runtime.identity.subject,
                expected_google_email=authenticated_runtime.identity.email,
            )
            roster_state["participants"] = roster_state["reader"].poll_once()
            try:
                from .participant_roster_state import ParticipantRosterStateStore
                roster_store = ParticipantRosterStateStore()
                roster_store.publish(delegation.delegation_id, meeting_title, roster_state["participants"])
            except Exception as exc:
                if roster_store is not None:
                    roster_store.clear(delegation.delegation_id)
                roster_store = None
                write(f"Live dashboard roster panel unavailable; terminal roster remains active ({type(exc).__name__}).")
            if roster_state["participants"]:
                names = ", ".join(
                    f"{item['display_label']} ({item['identity_kind']}; "
                    f"signed-in Google user resource {'present' if item['identity_verified'] else 'not present'})"
                    for item in roster_state["participants"]
                )
                write("Google Meet participant roster (platform labels only; not speaker attribution): " + names)
            else:
                write("Google Meet participant roster: no participants returned by the read-only API yet.")
        except Exception as exc:
            roster_state["reader"] = None
            write(
                "Google Meet participant roster unavailable; transcript capture continues without "
                f"roster enrichment ({type(exc).__name__})."
            )

        def poll_capture_once() -> int:
            nonlocal roster_store
            accepted = supervisor.poll_once()
            if accepted and roster_state["participants"]:
                try:
                    mapped = confirm_unverified_speakers(
                        pipeline, roster_state["participants"],
                        authenticated_google_subject=authenticated_runtime.identity.subject,
                        authenticated_google_email=authenticated_runtime.identity.email,
                        registry=speaker_registry, confirm=confirm, write=write,
                        prompted=prompted_speakers,
                    )
                    if mapped:
                        roster_state["confirmed_resources"].update(
                            context["participant_resource_id"]
                            for context in pipeline.participant_context()
                            if context.get("participant_resource_id")
                        )
                        from .participant_roster_state import preserve_confirmed_attribution
                        roster_state["participants"] = preserve_confirmed_attribution(
                            roster_state["participants"], roster_state["confirmed_resources"]
                        )
                        if roster_store is not None:
                            roster_store.publish(
                                delegation.delegation_id, meeting_title,
                                roster_state["participants"],
                            )
                except Exception as exc:
                    write(f"Speaker identity confirmation skipped safely ({type(exc).__name__}); unknown speakers remain unverified.")
            reader = roster_state["reader"]
            if reader is not None:
                roster_state["polls"] += 1
                refresh_after = max(1, (15 + poll_interval_seconds - 1) // poll_interval_seconds)
                if roster_state["polls"] >= refresh_after:
                    roster_state["polls"] = 0
                    try:
                        latest = reader.poll_once()
                        from .participant_roster_state import preserve_confirmed_attribution
                        latest = preserve_confirmed_attribution(
                            latest, roster_state["confirmed_resources"]
                        )
                        changed = latest != roster_state["participants"]
                        roster_state["participants"] = latest
                        if roster_store is not None:
                            try:
                                roster_store.publish(delegation.delegation_id, meeting_title, latest)
                            except Exception as exc:
                                roster_store.clear(delegation.delegation_id)
                                roster_store = None
                                write(f"Live dashboard roster panel disabled; terminal roster remains active ({type(exc).__name__}).")
                        if changed:
                            names = ", ".join(
                                f"{item['display_label']} ({item['identity_kind']}; "
                                f"signed-in Google user resource {'present' if item['identity_verified'] else 'not present'})"
                                for item in latest
                            ) or "no active participants"
                            write("Google Meet participant roster updated (not speaker attribution): " + names)
                    except Exception as exc:
                        roster_state["reader"] = None
                        if roster_store is not None:
                            roster_store.clear(delegation.delegation_id)
                            roster_store = None
                        write(
                            "Google Meet participant roster refresh stopped; transcript capture continues "
                            f"without roster enrichment ({type(exc).__name__})."
                        )
            return accepted

        write("Vexa bot join requested. Confirm it is admitted in the meeting host UI.")
        write(
            "Waiting for the first finalized transcript segment "
            f"(maximum {transcript_startup_timeout_seconds} seconds)."
        )
        write(
            "CAPTURE_ONLY active: no model inference, AI speech, participant response or commitments."
        )

        session_deadline = monotonic() + duration_minutes * 60
        startup_deadline = min(
            session_deadline,
            monotonic() + transcript_startup_timeout_seconds,
        )
        while monotonic() < startup_deadline:
            count = poll_capture_once()
            if count:
                first_segment_received = True
                write(f"First finalized transcript segment received; {count} new segment(s) accepted.")
                break
            remaining = startup_deadline - monotonic()
            if remaining > 0:
                sleep(min(poll_interval_seconds, remaining))

        if not first_segment_received:
            try:
                supervisor.stop()
            except MeetingCaptureError as exc:
                raise CaptureCommandError(
                    f"No transcript arrived and remote bot leave is unconfirmed: {exc}"
                ) from None
            raise CaptureCommandError(
                "No finalized transcript segment arrived before the startup timeout. "
                "The bot was stopped; no empty report was created. Check bot admission, "
                "Vexa STT routing and the meeting transcript endpoint."
            )

        while monotonic() < session_deadline:
            count = poll_capture_once()
            if count:
                write(f"New finalized transcript segments accepted: {count}")
            remaining = session_deadline - monotonic()
            if remaining > 0:
                sleep(min(poll_interval_seconds, remaining))
        supervisor.stop()
    except KeyboardInterrupt:
        write("Operator requested stop; stopping remote bot.")
        try:
            supervisor.stop()
        except MeetingCaptureError as exc:
            raise CaptureCommandError(str(exc)) from None
        if not first_segment_received:
            raise CaptureCommandError(
                "Capture interrupted before the first finalized transcript segment; no report was created."
            )
    except CaptureCommandError:
        raise
    except Exception as exc:
        raise CaptureCommandError(
            f"Capture stopped safely ({type(exc).__name__})."
        ) from None
    finally:
        if roster_store is not None:
            roster_store.clear(delegation.delegation_id)

    ended = clock()
    try:
        result = supervisor.export_founder_report(
            meeting_title=meeting_title,
            ended_at=ended,
            ai_disclosure=DISCLOSURE,
            output_path=output_path,
            file_format=file_format,
            platform_roster=tuple(roster_state["participants"]),
        )
    except Exception as exc:
        raise CaptureCommandError(
            f"Capture stopped, but report export failed ({type(exc).__name__})."
        ) from None
    write(f"Private founder-review report created: {result}")
    write("The report is not shared or sent. Review and correct it before external use.")
    return str(result)
