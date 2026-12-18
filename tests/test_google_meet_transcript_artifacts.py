import json
import unittest
import urllib.error
from datetime import datetime, timezone, timedelta

from quantum_ai.google_meet_transcript_artifacts import (
    GoogleMeetTranscriptArtifactImporter, MeetArtifactError,
)


class Response:
    def __init__(self, value):
        self.raw = json.dumps(value).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, limit=-1):
        return self.raw[:limit]


class TranscriptArtifactTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 17, 12, tzinfo=timezone.utc)
        self.record = "conferenceRecords/record-1"
        self.transcript = self.record + "/transcripts/transcript-1"
        self.details = {
            "name": self.record, "space": "spaces/abc-defg-hij",
            "startTime": "2026-12-17T10:00:00Z",
            "endTime": "2026-12-17T11:00:00Z",
        }
        self.entry = {
            "name": self.transcript + "/entries/entry-1",
            "text": "We will send the revised proposal.",
            "startTime": "2026-12-17T10:05:00Z",
            "endTime": "2026-12-17T10:05:08Z",
            "participant": self.record + "/participants/p1",
            "languageCode": "en-US",
        }

    def importer(self, pages):
        requests = []

        def opener(request, timeout):
            requests.append(request)
            path = request.full_url.split("?", 1)[0].removeprefix(
                "https://meet.googleapis.com/v2/"
            )
            if path == "conferenceRecords":
                return Response(pages["records"].pop(0))
            if path == self.record:
                return Response(self.details)
            if path == self.record + "/transcripts":
                return Response(pages["transcripts"].pop(0))
            if path == self.transcript + "/entries":
                return Response(pages["entries"].pop(0))
            raise AssertionError(path)

        importer = GoogleMeetTranscriptArtifactImporter(
            lambda: "synthetic-token", opener=opener, clock=lambda: self.now
        )
        return importer, requests

    def run_import(self, importer):
        return importer.import_conference(
            self.record, expected_space="spaces/abc-defg-hij",
            expected_start="2026-12-17T10:00:00Z",
            expected_end="2026-12-17T11:00:00Z",
        )

    def pages(self):
        return {
            "records": [{"conferenceRecords": [self.details]}],
            "transcripts": [{"transcripts": [{
                "name": self.transcript, "state": "FILE_GENERATED"
            }]}],
            "entries": [{"transcriptEntries": [self.entry]}],
        }


    def test_discovers_exact_record_for_delegated_occurrence(self):
        importer, _ = self.importer(self.pages())
        result = importer.discover_conference_record(
            expected_space="spaces/abc-defg-hij",
            expected_start="2026-12-17T10:00:00Z",
            expected_end="2026-12-17T11:00:00Z",
        )
        self.assertEqual(result, self.record)

    def test_discovery_rejects_ambiguous_conference_records(self):
        pages = self.pages()
        other = dict(self.details, name="conferenceRecords/record-2")
        pages["records"] = [{"conferenceRecords": [self.details, other]}]
        importer, _ = self.importer(pages)
        with self.assertRaisesRegex(MeetArtifactError, "Multiple conference records"):
            importer.discover_conference_record(
                expected_space="spaces/abc-defg-hij",
                expected_start="2026-12-17T10:00:00Z",
                expected_end="2026-12-17T11:00:00Z",
            )

    def test_imports_completed_transcript_and_preserves_provenance(self):
        importer, requests = self.importer(self.pages())
        result = self.run_import(importer)
        self.assertEqual(len(result.entries), 1)
        self.assertEqual(result.entries[0].resource_name, self.entry["name"])
        self.assertEqual(result.entries[0].participant, self.entry["participant"])
        self.assertTrue(all(r.get_header("Authorization") == "Bearer synthetic-token" for r in requests))

    def test_paginates_transcript_and_entry_lists(self):
        pages = self.pages()
        pages["transcripts"] = [
            {"transcripts": [], "nextPageToken": "next-transcripts"},
            {"transcripts": [{"name": self.transcript, "state": "FILE_GENERATED"}]},
        ]
        pages["entries"] = [
            {"transcriptEntries": [], "nextPageToken": "next-entries"},
            {"transcriptEntries": [self.entry]},
        ]
        importer, _ = self.importer(pages)
        self.assertEqual(len(self.run_import(importer).entries), 1)

    def test_missing_transcript_is_distinct_from_empty_transcript(self):
        pages = self.pages()
        pages["transcripts"] = [{"transcripts": []}]
        importer, _ = self.importer(pages)
        with self.assertRaisesRegex(MeetArtifactError, "Transcript not available"):
            self.run_import(importer)

    def test_permission_denial_is_reported_without_leaking_response(self):
        def opener(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 403, "denied", {}, None)
        importer = GoogleMeetTranscriptArtifactImporter(lambda: "token", opener=opener, clock=lambda: self.now)
        with self.assertRaisesRegex(MeetArtifactError, "denied access"):
            self.run_import(importer)

    def test_duplicate_entry_resource_is_idempotently_deduplicated(self):
        pages = self.pages()
        pages["entries"] = [{"transcriptEntries": [self.entry, self.entry]}]
        importer, _ = self.importer(pages)
        self.assertEqual(len(self.run_import(importer).entries), 1)

    def test_malformed_timestamp_fails_closed(self):
        pages = self.pages()
        pages["entries"][0]["transcriptEntries"][0]["startTime"] = "not-a-time"
        importer, _ = self.importer(pages)
        with self.assertRaisesRegex(MeetArtifactError, "malformed"):
            self.run_import(importer)

    def test_artifact_older_than_thirty_days_is_rejected(self):
        old = dict(self.details, startTime="2026-11-01T10:00:00Z",
                   endTime="2026-11-01T11:00:00Z")
        def opener(request, timeout):
            return Response(old)
        importer = GoogleMeetTranscriptArtifactImporter(lambda: "token", opener=opener, clock=lambda: self.now)
        with self.assertRaisesRegex(MeetArtifactError, "30-day"):
            importer.import_conference(
                self.record, expected_space="spaces/abc-defg-hij",
                expected_start="2026-11-01T10:00:00Z",
                expected_end="2026-11-01T11:00:00Z",
            )

    def test_wrong_space_and_wrong_participant_are_rejected(self):
        def opener(request, timeout):
            return Response(dict(self.details, space="spaces/other"))
        importer = GoogleMeetTranscriptArtifactImporter(lambda: "token", opener=opener, clock=lambda: self.now)
        with self.assertRaisesRegex(MeetArtifactError, "delegated meeting space"):
            self.run_import(importer)

        pages = self.pages()
        pages["entries"][0]["transcriptEntries"][0]["participant"] = "conferenceRecords/other/participants/p1"
        importer, _ = self.importer(pages)
        with self.assertRaisesRegex(MeetArtifactError, "Invalid participant resource"):
            self.run_import(importer)


    def test_expired_google_authorization_is_distinct(self):
        def opener(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 401, "expired", {}, None)
        importer = GoogleMeetTranscriptArtifactImporter(
            lambda: "synthetic-token", opener=opener, clock=lambda: self.now
        )
        with self.assertRaisesRegex(MeetArtifactError, "authorization expired"):
            self.run_import(importer)

    def test_generated_but_empty_transcript_is_distinct_from_missing_artifact(self):
        pages = self.pages()
        pages["entries"] = [{"transcriptEntries": []}]
        importer, _ = self.importer(pages)
        with self.assertRaisesRegex(MeetArtifactError, "artifact exists but contains no entries"):
            self.run_import(importer)

    def test_malformed_participant_resource_is_rejected(self):
        pages = self.pages()
        pages["entries"][0]["transcriptEntries"][0]["participant"] = (
            self.record + "/participants/"
        )
        importer, _ = self.importer(pages)
        with self.assertRaisesRegex(MeetArtifactError, "Invalid participant resource"):
            self.run_import(importer)

    def test_repeated_entry_page_token_fails_closed(self):
        pages = self.pages()
        pages["entries"] = [
            {"transcriptEntries": [], "nextPageToken": "repeat"},
            {"transcriptEntries": [], "nextPageToken": "repeat"},
        ]
        importer, _ = self.importer(pages)
        with self.assertRaisesRegex(MeetArtifactError, "repeated entry page token"):
            self.run_import(importer)



if __name__ == "__main__":
    unittest.main()
