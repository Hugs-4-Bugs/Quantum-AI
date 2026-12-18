import unittest
from datetime import datetime, timezone
from quantum_ai.capture_runner import CaptureCommandError, parse_aware_datetime, run_capture_command

from types import SimpleNamespace

def authenticated_runtime():
    identity = SimpleNamespace(email="mailtoprabhat72@gmail.com", subject="google-subject-123")
    compose = SimpleNamespace(running_services=("storage", "meeting-api", "runtime", "gateway"))
    return SimpleNamespace(identity=identity, compose=compose)

class CaptureRunnerTests(unittest.TestCase):
    def test_parse_timezone_aware_datetime(self):
        value = parse_aware_datetime("2026-12-10T10:00:00+05:30")
        self.assertEqual(value.utcoffset().total_seconds(), 19800)

    def test_parse_rejects_naive_datetime(self):
        with self.assertRaises(CaptureCommandError):
            parse_aware_datetime("2026-12-10T10:00:00")

    def test_parse_rejects_invalid_datetime(self):
        with self.assertRaises(CaptureCommandError):
            parse_aware_datetime("not-a-date")

    def test_capture_refuses_without_operator_consent_confirmation(self):
        from unittest.mock import Mock, patch
        with patch("quantum_ai.vexa_compose_stt_preflight.verify_compose_stt_route", return_value={"endpoint": "http://vexa-lite-whisper:8000", "network": "vexa-v012_vexa", "container": "vexa-lite-whisper", "health_status": "200"}), \
             patch("quantum_ai.vexa_compose_preflight.verify_authenticated_vexa_runtime", return_value=authenticated_runtime()), \
             patch("quantum_ai.vexa.VexaClient"), \
             patch("quantum_ai.vexa.load_local_vexa_key", return_value="local-test-key"), \
             self.assertRaisesRegex(CaptureCommandError, "cancelled"):
            run_capture_command(
                meeting_url="https://meet.google.com/abc-defg-hij",
                meeting_title="Test meeting",
                meeting_started_at="2026-12-10T10:00:00+00:00",
                duration_minutes=10,
                poll_interval_seconds=3,
                output_path="unused.pdf",
                file_format="pdf",
                confirm=lambda _prompt: "NO",
                write=lambda _message: None,
                clock=lambda: datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc),
            )


    def test_capture_fails_closed_when_local_stt_preflight_fails(self):
        from unittest.mock import patch
        from quantum_ai.vexa_compose_stt_preflight import VexaComposeSTTPreflightError
        now = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)
        messages = []
        with patch("quantum_ai.vexa_compose_preflight.verify_authenticated_vexa_runtime", return_value=authenticated_runtime()), \
             patch("quantum_ai.vexa_compose_stt_preflight.verify_compose_stt_route",
                   side_effect=VexaComposeSTTPreflightError("local STT unavailable")):
            with self.assertRaisesRegex(CaptureCommandError, "Local STT preflight failed"):
                run_capture_command(
                    meeting_url="https://meet.google.com/abc-defg-hij",
                    meeting_title="Test meeting",
                    meeting_started_at=now.isoformat(),
                    duration_minutes=1,
                    poll_interval_seconds=1,
                    output_path="unused.pdf",
                    file_format="pdf",
                    confirm=lambda _prompt: "YES",
                    write=messages.append,
                    clock=lambda: now,
                )
        self.assertEqual(messages, [])

    def test_capture_does_not_export_empty_report_when_no_transcript_arrives(self):
        from unittest.mock import Mock, patch
        now = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)
        supervisor = Mock()
        supervisor.poll_once.return_value = 0
        ticks = iter((0.0, 0.0, 0.0, 0.0, 11.0))
        with patch("quantum_ai.vexa_compose_stt_preflight.verify_compose_stt_route",
                   return_value={"endpoint": "http://vexa-lite-whisper:8000", "network": "vexa-v012_vexa", "container": "vexa-lite-whisper", "health_status": "200"}), \
             patch("quantum_ai.vexa_compose_preflight.verify_authenticated_vexa_runtime", return_value=authenticated_runtime()), \
             patch("quantum_ai.vexa.VexaClient"), \
             patch("quantum_ai.vexa.load_local_vexa_key", return_value="local-test-key"), \
             patch("quantum_ai.meeting_supervisor.MeetingCaptureSupervisor", return_value=supervisor), \
             patch("quantum_ai.macos_audio.MacOSSayTTS.synthesize") as tts_synthesize, \
             patch("quantum_ai.macos_audio.MacOSAudioHost.enqueue_speech") as speech_enqueue:
            with self.assertRaisesRegex(CaptureCommandError, "No finalized transcript segment"):
                run_capture_command(
                    meeting_url="https://meet.google.com/abc-defg-hij",
                    meeting_title="Test meeting",
                    meeting_started_at=now.isoformat(),
                    duration_minutes=1,
                    poll_interval_seconds=1,
                    transcript_startup_timeout_seconds=10,
                    output_path="unused.pdf",
                    file_format="pdf",
                    confirm=lambda _prompt: "YES",
                    write=lambda _message: None,
                    clock=lambda: now,
                    monotonic=lambda: next(ticks),
                    sleep=lambda _seconds: None,
                )
        supervisor.stop.assert_called_once()
        supervisor.export_founder_report.assert_not_called()
        delegation, readiness = supervisor.start.call_args.args
        from quantum_ai.policy import MeetingMode
        self.assertIs(delegation.mode, MeetingMode.CAPTURE_ONLY)
        self.assertFalse(readiness.go_inference_authorized)
        self.assertFalse(readiness.media_routes_approved)
        tts_synthesize.assert_not_called()
        speech_enqueue.assert_not_called()


    def test_founder_confirmation_maps_only_matching_authenticated_google_subject(self):
        from quantum_ai.capture_runner import confirm_unverified_speakers
        from quantum_ai.evidence_pipeline import MeetingEvidencePipeline
        from quantum_ai.speaker_attribution import SpeakerAttributionRegistry
        now = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)
        pipeline = MeetingEvidencePipeline("meeting")
        pipeline.grant_consent()
        pipeline.ingest(segment_id="s1", speaker_id="vexa:cluster-1", text="hello",
                        started_at=now, ended_at=now, final=True)
        participants = ({
            "participant_resource_name": "conferenceRecords/c/participants/p1",
            "display_label": "Founder", "identity_kind": "signed_in_user",
            "google_user_resource_id": "users/google-subject-123", "identity_verified": True,
        },)
        messages = []
        mapped = confirm_unverified_speakers(
            pipeline, participants, authenticated_google_subject="google-subject-123",
            authenticated_google_email="mailtoprabhat72@gmail.com",
            registry=SpeakerAttributionRegistry(), confirm=lambda _prompt: "YES 1",
            write=messages.append, prompted=set(),
        )
        self.assertEqual(mapped, 1)
        self.assertEqual(pipeline.evidence_index()[0].speaker_label, "Founder")
        self.assertTrue(any("Founder-confirmed" in item for item in messages))

    def test_founder_confirmation_does_not_guess_on_plain_yes(self):
        from quantum_ai.capture_runner import confirm_unverified_speakers
        from quantum_ai.evidence_pipeline import MeetingEvidencePipeline
        from quantum_ai.speaker_attribution import SpeakerAttributionRegistry
        now = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)
        pipeline = MeetingEvidencePipeline("meeting")
        pipeline.grant_consent()
        pipeline.ingest(segment_id="s1", speaker_id="vexa:cluster-1", text="hello",
                        started_at=now, ended_at=now, final=True)
        participants = ({
            "participant_resource_name": "conferenceRecords/c/participants/p1",
            "display_label": "Founder", "identity_kind": "signed_in_user",
            "google_user_resource_id": "users/google-subject-123", "identity_verified": True,
        },)
        mapped = confirm_unverified_speakers(
            pipeline, participants, authenticated_google_subject="google-subject-123",
            authenticated_google_email="mailtoprabhat72@gmail.com",
            registry=SpeakerAttributionRegistry(), confirm=lambda _prompt: "YES",
            write=lambda _message: None, prompted=set(),
        )
        self.assertEqual(mapped, 0)
        self.assertEqual(pipeline.evidence_index()[0].speaker_label, "Unverified speaker")

    def test_speaker_confirmation_refuses_client_and_anonymous_participants(self):
        from quantum_ai.capture_runner import confirm_unverified_speakers
        from quantum_ai.evidence_pipeline import MeetingEvidencePipeline
        from quantum_ai.speaker_attribution import SpeakerAttributionRegistry
        from unittest.mock import Mock
        now = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)
        pipeline = MeetingEvidencePipeline("meeting")
        pipeline.grant_consent()
        pipeline.ingest(segment_id="s1", speaker_id="vexa:cluster-1", text="hello",
                        started_at=now, ended_at=now, final=True)
        participants = (
            {"participant_resource_name":"conferenceRecords/c/participants/p1",
             "display_label":"Client","identity_kind":"signed_in_user",
             "google_user_resource_id":"users/client","identity_verified":True},
            {"participant_resource_name":"conferenceRecords/c/participants/p2",
             "display_label":"Anonymous","identity_kind":"anonymous",
             "google_user_resource_id":None,"identity_verified":False},
        )
        confirm = Mock(return_value="YES 1")
        mapped = confirm_unverified_speakers(
            pipeline, participants, authenticated_google_subject="google-subject-123",
            authenticated_google_email="mailtoprabhat72@gmail.com",
            registry=SpeakerAttributionRegistry(), confirm=confirm,
            write=lambda _message: None, prompted=set(),
        )
        self.assertEqual(mapped, 0)
        confirm.assert_not_called()
        self.assertEqual(pipeline.evidence_index()[0].speaker_label, "Unverified speaker")

    def test_capture_displays_roster_and_includes_it_in_private_report(self):
        from unittest.mock import Mock, patch
        now = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)
        supervisor = Mock()
        supervisor.poll_once.return_value = 1
        supervisor.export_founder_report.return_value = "private-report.pdf"
        reader = Mock()
        reader.poll_once.return_value = ({
            "participant_resource_name": "conferenceRecords/abc/participants/p1",
            "display_label": "Client",
            "identity_kind": "signed_in_user",
            "google_user_resource_id": "users/client",
            "identity_verified": True,
        },)
        ticks = iter((0.0, 0.0, 0.0, 61.0))
        with patch("quantum_ai.vexa_compose_stt_preflight.verify_compose_stt_route", return_value={"endpoint": "http://vexa-lite-whisper:8000", "network": "vexa-v012_vexa", "container": "vexa-lite-whisper", "health_status": "200"}), patch("quantum_ai.vexa_compose_preflight.verify_authenticated_vexa_runtime", return_value=authenticated_runtime()), patch("quantum_ai.vexa.VexaClient"), patch("quantum_ai.vexa.load_local_vexa_key", return_value="local-test-key"), patch("quantum_ai.meeting_supervisor.MeetingCaptureSupervisor", return_value=supervisor), patch("quantum_ai.meeting_roster.MeetingRosterReader.from_vault", return_value=reader) as roster_factory, patch("quantum_ai.participant_roster_state.ParticipantRosterStateStore") as store_factory:
            messages = []
            result = run_capture_command(
                meeting_url="https://meet.google.com/abc-defg-hij",
                meeting_title="Test meeting",
                meeting_started_at=now.isoformat(),
                duration_minutes=1,
                poll_interval_seconds=1,
                output_path="unused.pdf",
                file_format="pdf",
                confirm=lambda _prompt: "YES",
                write=messages.append,
                clock=lambda: now,
                monotonic=lambda: next(ticks),
                sleep=lambda _seconds: None,
            )
        self.assertEqual(result, "private-report.pdf")
        self.assertTrue(any("Client (signed_in_user" in item for item in messages))
        roster_factory.assert_called_once_with(
            "https://meet.google.com/abc-defg-hij",
            expected_google_subject="google-subject-123",
            expected_google_email="mailtoprabhat72@gmail.com",
        )
        store_factory.return_value.publish.assert_called_once()
        store_factory.return_value.clear.assert_called_once()
        self.assertEqual(
            supervisor.export_founder_report.call_args.kwargs["platform_roster"],
            reader.poll_once.return_value,
        )
        self.assertEqual(
            supervisor.export_founder_report.call_args.kwargs["meeting_title"], "Test meeting"
        )

    def test_capture_authentication_failure_happens_before_consent_prompt(self):
        from unittest.mock import Mock, patch
        now = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)
        messages = []
        confirm = Mock(return_value="YES")
        with patch("quantum_ai.vexa_compose_stt_preflight.verify_compose_stt_route",
                   return_value={"endpoint": "http://vexa-lite-whisper:8000", "network": "vexa-v012_vexa", "container": "vexa-lite-whisper", "health_status": "200"}), \
             patch("quantum_ai.vexa_compose_preflight.verify_authenticated_vexa_runtime", return_value=authenticated_runtime()), \
             patch("quantum_ai.vexa.VexaClient") as client_factory, \
             patch("quantum_ai.vexa.load_local_vexa_key", return_value="local-test-key"):
            client_factory.return_value.verify_authentication.side_effect = RuntimeError("unauthorized")
            with self.assertRaisesRegex(CaptureCommandError, "authentication"):
                run_capture_command(
                    meeting_url="https://meet.google.com/abc-defg-hij",
                    meeting_title="Test meeting",
                    meeting_started_at=now.isoformat(),
                    duration_minutes=1,
                    poll_interval_seconds=1,
                    output_path="unused.pdf",
                    file_format="pdf",
                    confirm=confirm,
                    write=messages.append,
                    clock=lambda: now,
                )
        confirm.assert_not_called()
        self.assertEqual(messages, [])

    def test_capture_runner_initializes_runtime_before_readiness_snapshot(self):
        from unittest.mock import Mock, patch
        now = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)
        supervisor = Mock()
        supervisor.export_founder_report.return_value = "private-report.pdf"
        ticks = iter((0.0, 0.0, 0.0, 61.0))
        with patch("quantum_ai.vexa_compose_stt_preflight.verify_compose_stt_route", return_value={"endpoint": "http://vexa-lite-whisper:8000", "network": "vexa-v012_vexa", "container": "vexa-lite-whisper", "health_status": "200"}), \
             patch("quantum_ai.vexa_compose_preflight.verify_authenticated_vexa_runtime", return_value=authenticated_runtime()), \
             patch("quantum_ai.vexa.VexaClient"), \
             patch("quantum_ai.vexa.load_local_vexa_key", return_value="local-test-key"), \
             patch("quantum_ai.meeting_supervisor.MeetingCaptureSupervisor", return_value=supervisor):
            result = run_capture_command(
                meeting_url="https://meet.google.com/abc-defg-hij",
                meeting_title="Test meeting",
                meeting_started_at=now.isoformat(),
                duration_minutes=1,
                poll_interval_seconds=1,
                output_path="unused.pdf",
                file_format="pdf",
                confirm=lambda _prompt: "YES",
                write=lambda _message: None,
                clock=lambda: now,
                monotonic=lambda: next(ticks),
                sleep=lambda _seconds: None,
            )
        self.assertEqual(result, "private-report.pdf")
        supervisor.start.assert_called_once()
        supervisor.poll_once.assert_called_once()
        supervisor.stop.assert_called_once()

if __name__ == "__main__":
    unittest.main()
