import unittest

from quantum_ai.google_meet_transcript_artifacts import TranscriptArtifact, TranscriptEntry
from quantum_ai.google_meet_artifact_report import build_meet_artifact_report


class MeetArtifactReportTests(unittest.TestCase):
    def artifact(self):
        return TranscriptArtifact(
            conference_record="conferenceRecords/conf-1",
            space="spaces/abc-defg-hij",
            conference_start="2026-12-17T10:00:00+00:00",
            conference_end="2026-12-17T11:00:00+00:00",
            transcript_resource="conferenceRecords/conf-1/transcripts/t1",
            entries=(
                TranscriptEntry(
                    resource_name="conferenceRecords/conf-1/transcripts/t1/entries/e1",
                    text="We need to review the proposal.",
                    start_time="2026-12-17T10:05:00+00:00",
                    end_time="2026-12-17T10:05:05+00:00",
                    participant="conferenceRecords/conf-1/participants/p1",
                    language_code="en-US",
                ),
                TranscriptEntry(
                    resource_name="conferenceRecords/conf-1/transcripts/t1/entries/e2",
                    text="Agreed, send the revised version.",
                    start_time="2026-12-17T10:06:00+00:00",
                    end_time="2026-12-17T10:06:04+00:00",
                    participant=None,
                    language_code="en-US",
                ),
            ),
            imported_at="2026-12-17T12:00:00+00:00",
        )

    def test_transcript_entries_flow_into_existing_report_as_unverified_evidence(self):
        report = build_meet_artifact_report(
            self.artifact(), meeting_id="abc-defg-hij", meeting_title="Client discovery"
        )
        self.assertEqual(report.platform, "google_meet_post_meeting_artifact")
        self.assertEqual(len(report.summary), 2)
        self.assertIn("We need to review the proposal.", report.summary[0])
        self.assertIn("Unverified speaker", report.summary[1])
        self.assertEqual(report.decisions, ())
        self.assertEqual(report.action_items, ())
        self.assertEqual(report.participant_context, ())
        self.assertIn("did not join or record this meeting live", report.ai_disclosure)

    def test_no_transcript_entries_produce_empty_evidence_draft_without_invention(self):
        artifact = self.artifact()
        artifact = TranscriptArtifact(
            conference_record=artifact.conference_record, space=artifact.space,
            conference_start=artifact.conference_start, conference_end=artifact.conference_end,
            transcript_resource=artifact.transcript_resource, entries=(),
            imported_at=artifact.imported_at,
        )
        report = build_meet_artifact_report(
            artifact, meeting_id="abc-defg-hij", meeting_title="Empty transcript"
        )
        self.assertEqual(report.summary, ())
        self.assertEqual(report.decisions, ())
        self.assertTrue(any("No final transcript segments" in item for item in report.transcript_limitations))

    def test_long_google_transcript_entry_is_split_without_text_loss(self):
        artifact = self.artifact()
        long_text = 'A' * 18_500
        long_entry = TranscriptEntry(
            resource_name='conferenceRecords/conf-1/transcripts/t1/entries/long',
            text=long_text, start_time='2026-12-17T10:10:00+00:00',
            end_time='2026-12-17T10:10:20+00:00',
            participant='conferenceRecords/conf-1/participants/p2', language_code='en-US',
        )
        artifact = TranscriptArtifact(
            conference_record=artifact.conference_record, space=artifact.space,
            conference_start=artifact.conference_start, conference_end=artifact.conference_end,
            transcript_resource=artifact.transcript_resource, entries=(long_entry,),
            imported_at=artifact.imported_at,
        )
        report = build_meet_artifact_report(artifact, meeting_id='abc-defg-hij', meeting_title='Long transcript')
        reconstructed = ''.join(line.split('] ', 1)[1].split(': ', 1)[1].split(' (evidence:', 1)[0] for line in report.summary)
        self.assertEqual(reconstructed, long_text)
        self.assertEqual(len(report.summary), 3)


    def test_long_transcript_preserves_whitespace_at_chunk_boundaries(self):
        artifact = self.artifact()
        text = ("A" * 7999) + " \n" + ("B" * 7999) + "  " + ("C" * 100)
        entry = TranscriptEntry(
            resource_name="conferenceRecords/conf-1/transcripts/t1/entries/whitespace",
            text=text, start_time="2026-12-17T10:10:00+00:00",
            end_time="2026-12-17T10:10:20+00:00",
            participant=None, language_code="en-US",
        )
        artifact = TranscriptArtifact(
            conference_record=artifact.conference_record, space=artifact.space,
            conference_start=artifact.conference_start, conference_end=artifact.conference_end,
            transcript_resource=artifact.transcript_resource, entries=(entry,),
            imported_at=artifact.imported_at,
        )
        report = build_meet_artifact_report(artifact, meeting_id="abc-defg-hij", meeting_title="Whitespace")
        reconstructed = "".join(
            line.split("] ", 1)[1].split(": ", 1)[1].split(" (evidence:", 1)[0]
            for line in report.summary
        )
        self.assertEqual(reconstructed, text)

    def test_equal_timestamp_chunks_keep_source_order(self):
        artifact = self.artifact()
        text = "FIRST-" + ("x" * 8000) + "SECOND-" + ("y" * 100)
        entry = TranscriptEntry(
            resource_name="conferenceRecords/conf-1/transcripts/t1/entries/order",
            text=text, start_time="2026-12-17T10:10:00+00:00",
            end_time="2026-12-17T10:10:00+00:00",
            participant=None, language_code="en-US",
        )
        artifact = TranscriptArtifact(
            conference_record=artifact.conference_record, space=artifact.space,
            conference_start=artifact.conference_start, conference_end=artifact.conference_end,
            transcript_resource=artifact.transcript_resource, entries=(entry,),
            imported_at=artifact.imported_at,
        )
        report = build_meet_artifact_report(artifact, meeting_id="abc-defg-hij", meeting_title="Order")
        rendered = "\\n".join(report.summary)
        self.assertLess(rendered.index("FIRST-"), rendered.index("SECOND-"))

    def test_rejects_unvalidated_artifact_input(self):
        with self.assertRaises(TypeError):
            build_meet_artifact_report({}, meeting_id="meeting", meeting_title="Meeting")


if __name__ == "__main__":
    unittest.main()
