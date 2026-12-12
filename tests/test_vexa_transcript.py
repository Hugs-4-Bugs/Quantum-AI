import unittest
from datetime import datetime, timezone
from unittest.mock import Mock

from quantum_ai.evidence_pipeline import MeetingEvidencePipeline
from quantum_ai.vexa import MeetingRef
from quantum_ai.vexa_transcript import (
    VexaTranscriptBridge, VexaTranscriptError, ingest_vexa_snapshot,
)


class VexaTranscriptTests(unittest.TestCase):
    def setUp(self):
        self.ref = MeetingRef("google_meet", "abc-defg-hij")
        self.started = datetime(2026, 12, 10, 10, tzinfo=timezone.utc)
        self.pipeline = MeetingEvidencePipeline("meeting-1")
        self.pipeline.grant_consent()
        self.payload = {
            "platform": "google_meet",
            "native_meeting_id": "abc-defg-hij",
            "segments": [
                {"start_time": 0.0, "end_time": 2.5, "text": "Hello",
                 "speaker": "Alice", "completed": True, "confidence": 0.91},
                {"start_time": 2.5, "end_time": 3.0, "text": "draft",
                 "speaker": "Bob", "completed": False},
            ],
        }

    def test_ingests_only_completed_and_labels_diarization_unverified(self):
        count = ingest_vexa_snapshot(self.payload, self.pipeline,
                                     meeting_ref=self.ref, meeting_started_at=self.started)
        items = self.pipeline.evidence_index()
        self.assertEqual(count, 1)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].speaker_label, "Unverified Vexa speaker: Alice")
        self.assertEqual(items[0].started_at, self.started)
        self.assertAlmostEqual(items[0].confidence, 0.91)

    def test_current_vexa_contract_start_end_fields_are_ingested(self):
        payload = {
            "platform": "google_meet",
            "native_meeting_id": "abc-defg-hij",
            "segments": [{
                "start": 1.25, "end": 2.75, "text": "Current contract",
                "speaker": "Speaker 1", "completed": True, "confidence": 0.88,
            }],
        }
        count = ingest_vexa_snapshot(
            payload, self.pipeline, meeting_ref=self.ref,
            meeting_started_at=self.started,
        )
        self.assertEqual(count, 1)
        item = self.pipeline.evidence_index()[0]
        self.assertEqual(item.text, "Current contract")
        self.assertEqual(item.started_at, self.started.replace(second=1, microsecond=250000))
        self.assertEqual(item.ended_at, self.started.replace(second=2, microsecond=750000))

    def test_absolute_timestamps_override_relative_offset_anchor(self):
        payload = {
            "platform": "google_meet",
            "native_meeting_id": "abc-defg-hij",
            "segments": [{
                "start": 1.0, "end": 2.0,
                "absolute_start_time": "2026-12-10T10:05:01.000Z",
                "absolute_end_time": "2026-12-10T10:05:02.000Z",
                "text": "Absolute time", "speaker": "Speaker 1",
                "completed": True,
            }],
        }
        ingest_vexa_snapshot(
            payload, self.pipeline, meeting_ref=self.ref,
            meeting_started_at=self.started,
        )
        item = self.pipeline.evidence_index()[0]
        self.assertEqual(item.started_at.isoformat(), "2026-12-10T10:05:01+00:00")
        self.assertEqual(item.ended_at.isoformat(), "2026-12-10T10:05:02+00:00")

    def test_naive_or_partial_absolute_timestamps_are_rejected(self):
        cases = [
            {"absolute_start_time": "2026-12-10T10:05:01", "absolute_end_time": "2026-12-10T10:05:02Z"},
            {"absolute_start_time": "2026-12-10T10:05:01Z"},
        ]
        for fields in cases:
            with self.subTest(fields=fields):
                payload = {
                    "platform": "google_meet",
                    "native_meeting_id": "abc-defg-hij",
                    "segments": [dict(
                        self.payload["segments"][0],
                        start=0.0, end=1.0, start_time=None, end_time=None,
                        **fields,
                    )],
                }
                payload["segments"][0].pop("start_time")
                payload["segments"][0].pop("end_time")
                with self.assertRaises(VexaTranscriptError):
                    ingest_vexa_snapshot(
                        payload, self.pipeline, meeting_ref=self.ref,
                        meeting_started_at=self.started,
                    )

    def test_conflicting_current_and_legacy_offsets_are_rejected(self):
        payload = {
            "platform": "google_meet",
            "native_meeting_id": "abc-defg-hij",
            "segments": [{
                "start": 1.0, "start_time": 1.5,
                "end": 2.0, "end_time": 2.0,
                "text": "Conflicting offsets", "completed": True,
            }],
        }
        with self.assertRaisesRegex(VexaTranscriptError, "conflict"):
            ingest_vexa_snapshot(
                payload, self.pipeline, meeting_ref=self.ref,
                meeting_started_at=self.started,
            )

    def test_repeat_snapshot_is_idempotent(self):
        ingest_vexa_snapshot(self.payload, self.pipeline,
                             meeting_ref=self.ref, meeting_started_at=self.started)
        count = ingest_vexa_snapshot(self.payload, self.pipeline,
                                     meeting_ref=self.ref, meeting_started_at=self.started)
        self.assertEqual(count, 0)
        self.assertEqual(len(self.pipeline.evidence_index()), 1)

    def test_wrong_meeting_rejected(self):
        payload = dict(self.payload, native_meeting_id="wrong-wrong-wrong")
        with self.assertRaises(VexaTranscriptError):
            ingest_vexa_snapshot(payload, self.pipeline,
                                 meeting_ref=self.ref, meeting_started_at=self.started)

    def test_invalid_offsets_rejected(self):
        payload = dict(self.payload)
        payload["segments"] = [dict(self.payload["segments"][0], start_time=-1)]
        with self.assertRaises(VexaTranscriptError):
            ingest_vexa_snapshot(payload, self.pipeline,
                                 meeting_ref=self.ref, meeting_started_at=self.started)

    def test_invalid_confidence_rejected(self):
        for confidence in (-0.1, 1.1, float("nan"), float("inf")):
            payload = dict(self.payload)
            payload["segments"] = [dict(self.payload["segments"][0], confidence=confidence)]
            with self.subTest(confidence=confidence), self.assertRaises(VexaTranscriptError):
                ingest_vexa_snapshot(payload, self.pipeline,
                                     meeting_ref=self.ref, meeting_started_at=self.started)

    def test_timezone_without_offset_rejected(self):
        with self.assertRaises(VexaTranscriptError):
            ingest_vexa_snapshot(self.payload, self.pipeline,
                                 meeting_ref=self.ref,
                                 meeting_started_at=datetime(2026, 12, 10, 10, tzinfo=__import__("datetime").timezone.utc).replace(tzinfo=None))


    def test_consent_withdrawal_blocks_ingestion(self):
        self.pipeline.withdraw_consent()
        with self.assertRaises(VexaTranscriptError):
            ingest_vexa_snapshot(self.payload, self.pipeline,
                                 meeting_ref=self.ref, meeting_started_at=self.started)

    def test_bridge_polls_and_stops_remote_bot(self):
        client = Mock()
        client.get_transcript.return_value = self.payload
        bridge = VexaTranscriptBridge(client, meeting_ref=self.ref,
                                      pipeline=self.pipeline, meeting_started_at=self.started)
        self.assertEqual(bridge.poll_once(), 1)
        bridge.stop()
        client.leave_google_meet.assert_called_once_with(self.ref.native_meeting_id)
        with self.assertRaises(VexaTranscriptError):
            bridge.poll_once()


if __name__ == "__main__":
    unittest.main()
