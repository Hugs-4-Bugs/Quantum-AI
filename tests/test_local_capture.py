from __future__ import annotations

import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path

from quantum_ai.local_capture import (
    LocalCaptureError,
    build_local_capture_report,
    list_local_capture_sessions,
    load_local_capture_session,
)


class LocalCaptureImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "granola.db"
        self.started = "2026-12-20T10:00:00+00:00"
        self.ended = "2026-12-20T10:30:00+00:00"
        with sqlite3.connect(self.database) as db:
            db.executescript("""
                CREATE TABLE sessions (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL, started_at TEXT NOT NULL,
                    ended_at TEXT, duration_secs REAL, audio_path TEXT NOT NULL
                );
                CREATE TABLE segments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL, start REAL NOT NULL, end REAL NOT NULL,
                    text TEXT NOT NULL, language TEXT, source TEXT NOT NULL DEFAULT 'mic'
                );
            """)
            db.execute(
                "INSERT INTO sessions VALUES (?, ?, ?, ?, ?, ?)",
                ("session-1", "Client discovery", self.started, self.ended, 1800.0, "/recordings/session-1"),
            )
            db.executemany(
                "INSERT INTO segments(session_id,start,end,text,language,source) VALUES(?,?,?,?,?,?)",
                [
                    ("session-1", 1.0, 3.0, "Good morning.", "en", "system"),
                    ("session-1", 4.0, 6.0, "Good morning, everyone.", "en", "mic"),
                ],
            )

    def tearDown(self):
        self.temp.cleanup()

    def test_list_sessions_returns_metadata_without_transcript(self):
        rows = list_local_capture_sessions(self.database)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["id"], "session-1")
        self.assertEqual(rows[0]["segment_count"], 2)
        self.assertNotIn("text", rows[0])

    def test_load_session_is_read_only_and_preserves_source_channels(self):
        before = hashlib.sha256(self.database.read_bytes()).hexdigest()
        session = load_local_capture_session("session-1", self.database)
        after = hashlib.sha256(self.database.read_bytes()).hexdigest()
        self.assertEqual(before, after)
        self.assertEqual(session.title, "Client discovery")
        self.assertEqual([item.source for item in session.segments], ["system", "mic"])
        self.assertEqual(session.segments[0].text, "Good morning.")

    def test_missing_session_is_rejected(self):
        with self.assertRaisesRegex(LocalCaptureError, "does not exist"):
            load_local_capture_session("missing", self.database)

    def test_active_recording_is_rejected(self):
        with sqlite3.connect(self.database) as db:
            db.execute("UPDATE sessions SET ended_at=NULL WHERE id='session-1'")
        with self.assertRaisesRegex(LocalCaptureError, "still recording"):
            load_local_capture_session("session-1", self.database)

    def test_unknown_audio_source_is_rejected(self):
        with sqlite3.connect(self.database) as db:
            db.execute("UPDATE segments SET source='loopback-spoof' WHERE id=1")
        with self.assertRaisesRegex(LocalCaptureError, "unsupported audio source"):
            load_local_capture_session("session-1", self.database)

    def test_out_of_range_segment_timing_is_rejected(self):
        with sqlite3.connect(self.database) as db:
            db.execute("UPDATE segments SET end=999999 WHERE id=1")
        with self.assertRaisesRegex(LocalCaptureError, "invalid timing"):
            load_local_capture_session("session-1", self.database)

    def test_symlink_database_is_rejected(self):
        link = Path(self.temp.name) / "linked.db"
        link.symlink_to(self.database)
        with self.assertRaisesRegex(LocalCaptureError, "non-symlink"):
            load_local_capture_session("session-1", link)

    def test_report_keeps_speakers_unverified_and_does_not_infer_actions(self):
        session = load_local_capture_session("session-1", self.database)
        report = build_local_capture_report(
            session, meeting_id="meeting-1", meeting_title="Client discovery"
        )
        self.assertEqual(report.platform, "google_meet_local_audio_capture")
        self.assertEqual(len(report.summary), 2)
        self.assertTrue(all("Unverified speaker" in row for row in report.summary))
        self.assertEqual(report.decisions, ())
        self.assertEqual(report.action_items, ())
        self.assertIn("human-operated", report.ai_disclosure)
        self.assertIn("unverified", report.ai_disclosure.lower())
        self.assertEqual(report.participant_context, ())

    def test_report_builder_rejects_unvalidated_session(self):
        with self.assertRaises(TypeError):
            build_local_capture_report(
                {}, meeting_id="meeting-1", meeting_title="Client discovery"
            )


if __name__ == "__main__":
    unittest.main()
