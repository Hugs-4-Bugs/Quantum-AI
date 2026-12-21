"""Explicitly driven meeting capture supervisor for Vexa + evidence + report draft.

No background threads, scheduling, inference, audio playback or lobby automation.
The host application must call poll_once; every poll rechecks consent.
"""
from __future__ import annotations

from datetime import datetime

from .evidence_pipeline import MeetingEvidencePipeline
from .evidence_report import build_report_draft
from .meeting_runtime import MeetingRuntime, SessionState, ConsentState
from .policy import Delegation, RuntimeReadiness, GateDecision, PolicyResult
from .report import MeetingReport
from .report_export import export_report, report_to_dict, save_report_json, default_report_output_path
from .audit import AuditEventType, new_audit_event
from .vexa import VexaClient, VexaError, parse_google_meet_url
from .vexa_transcript import VexaTranscriptBridge, VexaTranscriptError


class MeetingCaptureError(RuntimeError):
    pass


class MeetingCaptureSupervisor:
    def __init__(
        self,
        *,
        client: VexaClient,
        runtime: MeetingRuntime,
        pipeline: MeetingEvidencePipeline,
        meeting_url: str,
        meeting_started_at: datetime,
        audit_ledger=None,
        delegation_id: str = "delegation-unspecified",
        actor_ref: str = "founder",
    ) -> None:
        self.client, self.runtime, self.pipeline = client, runtime, pipeline
        self.meeting_url, self.meeting_started_at = meeting_url, meeting_started_at
        self.audit_ledger, self.delegation_id, self.actor_ref = audit_ledger, delegation_id, actor_ref
        self._bridge: VexaTranscriptBridge | None = None
        self._started = False
        self._stopped = False
        self._remote_joined = False
        self._transcript_confirmed = False

    def _audit(self, event_type: AuditEventType, reason: str) -> None:
        if self.audit_ledger is not None:
            event = new_audit_event(event_type, self.delegation_id, self.runtime.meeting_id, self.actor_ref, reason)
            self.audit_ledger.append(event)

    def start(self, delegation: Delegation, readiness: RuntimeReadiness) -> dict:
        if self._started or self._stopped:
            raise MeetingCaptureError("Meeting supervisor cannot be restarted.")
        snapshot = self.runtime.snapshot()
        if snapshot.state is not SessionState.ACTIVE or snapshot.consent is not ConsentState.GRANTED or not snapshot.capture_enabled:
            raise MeetingCaptureError("Runtime must be active with participant consent before joining.")
        if not self.pipeline.consent_active:
            raise MeetingCaptureError("Transcript evidence pipeline consent is inactive.")
        if self.meeting_started_at.tzinfo is None or self.meeting_started_at.utcoffset() is None:
            raise MeetingCaptureError("Meeting start time must be timezone-aware with a valid UTC offset.")
        ref = parse_google_meet_url(self.meeting_url)
        if delegation != self.runtime.delegation:
            raise MeetingCaptureError(
                "Runtime authority must be bound to the exact delegation being validated."
            )
        if (delegation.meeting_id != ref.native_meeting_id
                or self.runtime.meeting_id != ref.native_meeting_id
                or self.pipeline.meeting_id != ref.native_meeting_id):
            raise MeetingCaptureError("Delegation, runtime, evidence pipeline and Meet URL must identify the same meeting.")
        try:
            self._audit(AuditEventType.DELEGATION_ACCEPTED, "delegation_validated")
            self._audit(AuditEventType.CONSENT_GRANTED, "capture_consent_active")
            response = self.client.join_google_meet(delegation, readiness, self.meeting_url)
            # POST /bots acknowledges a join request; it does not prove the
            # browser bot was admitted or that transcription is flowing.
            self._remote_joined = True
            self._audit(AuditEventType.BOT_JOIN_REQUESTED, "vexa_join_request_accepted")
            self._bridge = VexaTranscriptBridge(
                self.client, meeting_ref=ref, pipeline=self.pipeline,
                meeting_started_at=self.meeting_started_at,
            )
            self._started = True
            return response
        except Exception as exc:
            self._abort()
            raise MeetingCaptureError(f"Meeting join failed closed ({type(exc).__name__}).") from None

    def poll_once(self) -> int:
        if not self._started or self._stopped or self._bridge is None:
            raise MeetingCaptureError("Meeting capture is not active.")
        snapshot = self.runtime.snapshot()
        if snapshot.state is not SessionState.ACTIVE or snapshot.consent is not ConsentState.GRANTED or not snapshot.capture_enabled or not self.pipeline.consent_active:
            self._abort()
            raise MeetingCaptureError("Consent or runtime state changed; remote capture stopped.")
        try:
            accepted = self._bridge.poll_once()
            if accepted and not self._transcript_confirmed:
                self._transcript_confirmed = True
                self._audit(AuditEventType.TRANSCRIPT_RECEIVED, "first_finalized_transcript_segment")
            return accepted
        except Exception as exc:
            self._abort()
            raise MeetingCaptureError(f"Transcript polling failed closed ({type(exc).__name__}).") from None

    def request_commitment(
        self, *, commitment_type: str, action_summary: str, native_receipt: dict,
    ) -> PolicyResult:
        """Evaluate a high-impact action against runtime policy and one-use native approval.

        This method never executes the action. A caller receives only a policy
        decision; any future side-effect adapter must independently enforce its
        own exact-event allowlist and idempotency contract.
        """
        from .founder_approval import evidence_from_receipt, FounderApprovalReceiptError

        snapshot = self.runtime.snapshot()
        if (
            not self._started or self._stopped or not self._remote_joined
            or snapshot.state is not SessionState.ACTIVE
            or snapshot.consent is not ConsentState.GRANTED
            or not snapshot.capture_enabled
            or not self.pipeline.consent_active
        ):
            result = PolicyResult(
                GateDecision.BLOCK,
                "commitment authorization requires an active, consented, exact-event runtime",
            )
        else:
            try:
                evidence = evidence_from_receipt(native_receipt)
            except FounderApprovalReceiptError:
                evidence = None
            if evidence is None:
                result = PolicyResult(GateDecision.BLOCK, "a valid native founder approval receipt is required")
            else:
                result = self.runtime.request_commitment(
                    commitment_type, evidence, action_summary=action_summary,
                )
        event = (
            AuditEventType.COMMITMENT_AUTHORIZED
            if result.decision is GateDecision.ALLOW
            else AuditEventType.COMMITMENT_BLOCKED
        )
        self._audit(
            event,
            "founder_approval_policy_allowed" if event is AuditEventType.COMMITMENT_AUTHORIZED
            else "founder_approval_policy_blocked",
        )
        return result

    def stop(self) -> None:
        """Stop remote capture; retain evidence only after confirmed remote leave."""
        stop_error = False
        if self._stopped:
            # A previous leave request may have failed. Keep the remote-joined
            # flag and allow an explicit retry instead of silently abandoning it.
            if self._remote_joined:
                try:
                    self.client.leave_google_meet(
                        parse_google_meet_url(self.meeting_url).native_meeting_id
                    )
                    self._remote_joined = False
                    self._audit(AuditEventType.BOT_LEFT, "remote_leave_confirmed_on_retry")
                except Exception:
                    raise MeetingCaptureError(
                        "Remote bot leave remains unconfirmed; transcript evidence is purged."
                    ) from None
            return

        self._stopped = True
        try:
            if self._bridge is not None:
                self._bridge.stop(stop_remote_bot=True)
            elif self._remote_joined:
                self.client.leave_google_meet(parse_google_meet_url(self.meeting_url).native_meeting_id)
            self._remote_joined = False
        except Exception:
            stop_error = True
        finally:
            self.runtime.stop()

        if not stop_error and self._started:
            self._audit(AuditEventType.BOT_LEFT, "remote_leave_confirmed")
        if stop_error:
            # Preserve _remote_joined so stop() can retry the remote leave.
            # A remote participant may still be present, so purge transcript
            # evidence and block all report generation immediately.
            self.pipeline.withdraw_consent()
            self.runtime.withdraw_consent("remote bot leave could not be confirmed")
            self._audit(AuditEventType.RUNTIME_BLOCKED, "remote_leave_unconfirmed_evidence_purged")
            raise MeetingCaptureError(
                "Remote bot leave could not be confirmed; transcript evidence was purged and report generation is blocked."
            )

    def withdraw_consent(self) -> None:
        """Stop remote capture and purge all in-memory transcript evidence."""
        stop_error = None
        try:
            self.stop()
        except Exception as exc:
            stop_error = exc
        finally:
            self.pipeline.withdraw_consent()
            self.runtime.withdraw_consent("participant withdrew consent")
        self._audit(AuditEventType.CONSENT_WITHDRAWN, "participant_withdrew_consent")
        if stop_error is not None:
            raise stop_error

    def build_founder_report_draft(
        self, *, meeting_title: str, ended_at: datetime, ai_disclosure: str,
        platform_roster: tuple[dict[str, str | bool | None], ...] = (),
    ) -> MeetingReport:
        if not self._stopped:
            raise MeetingCaptureError("Stop capture before building the founder report draft.")
        if not self.pipeline.consent_active:
            raise MeetingCaptureError("Active consent is unavailable; report generation is blocked.")
        return build_report_draft(
            self.pipeline, meeting_title=meeting_title, platform="google_meet",
            started_at=self.meeting_started_at, ended_at=ended_at,
            ai_disclosure=ai_disclosure, platform_roster=platform_roster,
        )

    def export_founder_report(
        self, *, meeting_title: str, ended_at: datetime, ai_disclosure: str,
        output_path: str, file_format: str,
        platform_roster: tuple[dict[str, str | bool | None], ...] = (),
    ):
        """Build and export a private report from stopped, consented live evidence.

        This is founder-invoked only. It never sends or shares the report.
        """
        report = self.build_founder_report_draft(
            meeting_title=meeting_title, ended_at=ended_at,
            ai_disclosure=ai_disclosure, platform_roster=platform_roster,
        )
        source_path = default_report_output_path(meeting_title, "json", directory=__import__("pathlib").Path(output_path).expanduser().parent)
        save_report_json(report_to_dict(report), source_path)
        result = export_report(report, output_path, file_format)
        self._audit(AuditEventType.REPORT_CREATED, "founder_report_exported_with_structured_source")
        return result

    def _abort(self) -> None:
        self._stopped = True
        if self._bridge is not None:
            try:
                self._bridge.stop(stop_remote_bot=True)
            except Exception:
                pass
        elif self._remote_joined:
            try:
                self.client.leave_google_meet(parse_google_meet_url(self.meeting_url).native_meeting_id)
            except Exception:
                pass
        self._remote_joined = False
        self.pipeline.withdraw_consent()
        self.runtime.stop()
