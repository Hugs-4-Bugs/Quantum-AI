import unittest
from datetime import datetime, timedelta, timezone

from quantum_ai.evidence_pipeline import EvidencePipelineError, MeetingEvidencePipeline


class EvidencePipelineTests(unittest.TestCase):
    def setUp(self):
        self.pipeline = MeetingEvidencePipeline("meeting-1")
        self.start = datetime(2026, 12, 10, 12, tzinfo=timezone.utc)
        self.pipeline.grant_consent()

    def test_ingests_final_segment_and_creates_stable_reference(self):
        item = self.pipeline.ingest(
            segment_id="s1", speaker_id="sp1", text="We need a proposal.",
            started_at=self.start, ended_at=self.start + timedelta(seconds=2),
            final=True, confidence=0.98,
        )
        self.assertTrue(item.evidence_ref.startswith("transcript:"))
        self.assertEqual(item.speaker_label, "Unverified speaker")

    def test_partial_segments_are_not_retained(self):
        item = self.pipeline.ingest(
            segment_id="s1", speaker_id="sp1", text="partial",
            started_at=self.start, ended_at=self.start, final=False,
        )
        self.assertIsNone(item)
        self.assertEqual(self.pipeline.evidence_index(), ())

    def test_duplicate_segment_is_ignored(self):
        args = dict(segment_id="s1", speaker_id="sp1", text="hello",
                    started_at=self.start, ended_at=self.start, final=True)
        self.assertIsNotNone(self.pipeline.ingest(**args))
        self.assertIsNone(self.pipeline.ingest(**args))
        self.assertEqual(len(self.pipeline.evidence_index()), 1)

    def test_free_form_speaker_label_cannot_establish_identity(self):
        with self.assertRaises(EvidencePipelineError):
            self.pipeline.map_speaker("sp1", "Client representative")
        item = self.pipeline.ingest(
            segment_id="s1", speaker_id="sp1", text="hello",
            started_at=self.start, ended_at=self.start, final=True,
        )
        self.assertEqual(item.speaker_label, "Unverified speaker")

    def test_verified_identity_registry_mapping_is_applied(self):
        from quantum_ai.speaker_attribution import AttributionBasis, SpeakerAttributionRegistry
        registry = SpeakerAttributionRegistry()
        identity = registry.confirm(
            speaker_id="vexa:cluster-1", participant_resource_id="participants/123",
            display_label="Founder", basis=AttributionBasis.FOUNDER_LIVE_CONFIRMATION,
            confirmed_by="founder-local-session",
        )
        self.pipeline.map_verified_speaker(identity)
        item = self.pipeline.ingest(
            segment_id="s-verified", speaker_id="vexa:cluster-1", text="hello",
            started_at=self.start, ended_at=self.start, final=True,
        )
        self.assertEqual(item.speaker_label, "Founder")
        participant = self.pipeline.participant_context()[0]
        self.assertEqual(participant["participant_resource_id"], "participants/123")
        self.assertEqual(participant["attribution_basis"], "founder_live_confirmation")

    def test_verified_mapping_rejects_arbitrary_label_objects(self):
        with self.assertRaises(EvidencePipelineError):
            self.pipeline.map_verified_speaker({"speaker_id": "sp1", "display_label": "Alice"})

    def test_mapping_after_ingestion_backfills_existing_transcript_segments(self):
        from quantum_ai.speaker_attribution import AttributionBasis, SpeakerAttributionRegistry
        item = self.pipeline.ingest(
            segment_id="before-confirmation", speaker_id="vexa:cluster-1", text="hello",
            started_at=self.start, ended_at=self.start, final=True,
        )
        self.assertEqual(item.speaker_label, "Unverified speaker")
        registry = SpeakerAttributionRegistry()
        identity = registry.confirm(
            speaker_id="vexa:cluster-1", participant_resource_id="conferenceRecords/c/participants/p1",
            display_label="Client", basis=AttributionBasis.FOUNDER_LIVE_CONFIRMATION,
            confirmed_by="founder_operator",
        )
        self.pipeline.map_verified_speaker(identity)
        updated = self.pipeline.evidence_index()[0]
        self.assertEqual(updated.speaker_label, "Client")
        self.assertEqual(updated.participant_resource_id, "conferenceRecords/c/participants/p1")
        self.assertEqual(updated.attribution_basis, "founder_live_confirmation")

    def test_verified_mapping_rejects_forged_speaker_identity(self):
        from quantum_ai.speaker_attribution import SpeakerIdentity, AttributionBasis
        forged = SpeakerIdentity(
            speaker_id="sp1", participant_resource_id="participants/1",
            display_label="Alice", basis=AttributionBasis.FOUNDER_LIVE_CONFIRMATION,
            confirmed_by="forged", _proof=object(),
        )
        with self.assertRaises(EvidencePipelineError):
            self.pipeline.map_verified_speaker(forged)

    def test_withdrawal_stops_and_purges_in_memory_evidence(self):
        self.pipeline.ingest(
            segment_id="s1", speaker_id="sp1", text="hello",
            started_at=self.start, ended_at=self.start, final=True,
        )
        self.pipeline.withdraw_consent()
        with self.assertRaises(EvidencePipelineError):
            self.pipeline.ingest(
                segment_id="s2", speaker_id="sp1", text="no",
                started_at=self.start, ended_at=self.start, final=True,
            )
        self.assertEqual(self.pipeline._evidence, [])

    def test_timestamp_with_tzinfo_but_no_utc_offset_is_rejected(self):
        from datetime import tzinfo

        class InvalidTimezone(tzinfo):
            def utcoffset(self, dt):
                return None

        invalid = datetime(2026, 12, 10, tzinfo=InvalidTimezone())
        with self.assertRaises(EvidencePipelineError):
            self.pipeline.ingest(
                segment_id="s-invalid-tz", speaker_id="sp1", text="hello",
                started_at=invalid, ended_at=invalid, final=True,
            )

    def test_non_finite_or_non_numeric_confidence_is_rejected(self):
        for index, confidence in enumerate((float("nan"), float("inf"), float("-inf"), True, "0.9")):
            with self.subTest(confidence=confidence), self.assertRaises(EvidencePipelineError):
                self.pipeline.ingest(
                    segment_id=f"s-confidence-{index}", speaker_id="sp1", text="hello",
                    started_at=self.start, ended_at=self.start, final=True,
                    confidence=confidence,
                )

    def test_blank_speaker_label_is_rejected(self):
        with self.assertRaises(ValueError):
            self.pipeline.map_speaker("sp1", "   ")

    def test_naive_timestamp_is_rejected(self):
        with self.assertRaises(EvidencePipelineError):
            self.pipeline.ingest(
                segment_id="s1", speaker_id="sp1", text="hello",
                started_at=datetime(2026, 12, 10), ended_at=datetime(2026, 12, 10),
                final=True,
            )


if __name__ == "__main__":
    unittest.main()
