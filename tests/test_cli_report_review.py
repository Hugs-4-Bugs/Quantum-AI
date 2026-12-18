import contextlib
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from quantum_ai.cli import main


class ReportReviewCliTests(unittest.TestCase):
    def sample(self):
        return {
            "meeting_title": "Founder review",
            "platform": "google_meet_post_meeting_artifact",
            "started_at": "2026-12-18T10:00:00+05:30",
            "ended_at": "2026-12-18T10:30:00+05:30",
            "ai_disclosure": "Post-meeting artifact import; no live participation.",
            "consent_status": "Founder confirmed import consent.",
            "participants": ["Unverified speaker"],
            "summary": ["[2026-12-18T10:05:00+00:00] Unverified speaker: We may need a proposal."],
            "decisions": [],
            "action_items": [],
            "risks": [],
            "open_questions": [],
            "transcript_limitations": ["Participant statements are unverified."],
            "evidence_register": [{
                "source_ref": "transcript:abc123",
                "statement": "We may need a proposal.",
                "confidence": "0.88",
                "kind": "participant_assertion",
                "speaker": "Unverified speaker",
                "verified_by_founder": False,
            }],
            "review_status": "PENDING_FOUNDER_REVIEW",
            "review_history": [],
        }

    def invoke(self, input_path, output_path, *, source_ref="transcript:abc123",
               kind="request", replacement="The client requested a proposal.",
               founder_note="Confirmed against the founder's notes."):
        stdout, stderr = __import__("io").StringIO(), __import__("io").StringIO()
        argv = [
            "quantum-ai", "report", "correct",
            "--input", str(input_path),
            "--output", str(output_path),
            "--source-ref", source_ref,
            "--kind", kind,
            "--founder-note", founder_note,
        ]
        if replacement is not None:
            argv += ["--replacement", replacement]
        with (
            patch.object(sys, "argv", argv),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            code = main()
        return code, stdout.getvalue(), stderr.getvalue()

    def test_cli_writes_new_private_corrected_json_without_mutating_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.json"
            source.write_text(json.dumps(self.sample()), encoding="utf-8")
            source.chmod(0o600)
            original = source.read_bytes()
            output = root / "corrected.json"
            code, stdout, stderr = self.invoke(source, output)
            self.assertEqual(code, 0, stderr)
            self.assertIn("source report was not modified", stdout)
            self.assertEqual(source.read_bytes(), original)
            self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o600)
            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(payload["evidence_register"][0]["kind"], "request")
            self.assertTrue(payload["evidence_register"][0]["verified_by_founder"])
            self.assertEqual(payload["review_status"], "FOUNDER_REVIEWED")
            self.assertNotIn("We may need a proposal.", " ".join(payload["summary"]))
            self.assertIn("The client requested a proposal.", " ".join(payload["summary"]))
            self.assertEqual(len(payload["review_history"]), 1)

    def test_cli_keeps_report_pending_until_every_evidence_row_is_reviewed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = self.sample()
            payload["evidence_register"].append({
                "source_ref": "transcript:def456",
                "statement": "A second statement remains unreviewed.",
                "confidence": "0.70",
                "kind": "participant_assertion",
                "speaker": "Unverified speaker",
                "verified_by_founder": False,
            })
            source = root / "source.json"
            source.write_text(json.dumps(payload), encoding="utf-8")
            source.chmod(0o600)
            output = root / "corrected.json"
            code, stdout, stderr = self.invoke(source, output)
            self.assertEqual(code, 0, stderr)
            corrected = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(corrected["evidence_register"][0]["verified_by_founder"], True)
            self.assertEqual(corrected["evidence_register"][1]["verified_by_founder"], False)
            self.assertEqual(corrected["review_status"], "PENDING_FOUNDER_REVIEW")

    def test_cli_refuses_to_overwrite_existing_corrected_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.json"
            source.write_text(json.dumps(self.sample()), encoding="utf-8")
            source.chmod(0o600)
            output = root / "corrected.json"
            output.write_text("do not overwrite", encoding="utf-8")
            code, stdout, stderr = self.invoke(source, output)
            self.assertEqual(code, 2)
            self.assertIn("already exists", stderr)
            self.assertEqual(output.read_text(encoding="utf-8"), "do not overwrite")

    def test_cli_refuses_correction_output_in_non_private_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.json"
            source.write_text(json.dumps(self.sample()), encoding="utf-8")
            source.chmod(0o600)
            public_dir = root / "public"
            public_dir.mkdir()
            public_dir.chmod(0o755)
            output = public_dir / "corrected.json"
            code, stdout, stderr = self.invoke(source, output)
            self.assertEqual(code, 2)
            self.assertIn("owner-only permissions", stderr)
            self.assertFalse(output.exists())

    def test_cli_rejects_unknown_source_reference_without_creating_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.json"
            source.write_text(json.dumps(self.sample()), encoding="utf-8")
            source.chmod(0o600)
            output = root / "corrected.json"
            code, stdout, stderr = self.invoke(source, output, source_ref="transcript:missing")
            self.assertEqual(code, 2)
            self.assertIn("exactly one", stderr)
            self.assertFalse(output.exists())


    def test_cli_rejects_symlinked_source_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.json"
            source.write_text(json.dumps(self.sample()), encoding="utf-8")
            source.chmod(0o600)
            link = root / "source-link.json"
            link.symlink_to(source)
            output = root / "corrected.json"
            code, stdout, stderr = self.invoke(link, output)
            self.assertEqual(code, 2)
            self.assertIn("regular, non-symlink", stderr)
            self.assertFalse(output.exists())

    def test_cli_rejects_group_or_world_readable_source_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.json"
            source.write_text(json.dumps(self.sample()), encoding="utf-8")
            source.chmod(0o644)
            output = root / "corrected.json"
            code, stdout, stderr = self.invoke(source, output)
            self.assertEqual(code, 2)
            self.assertIn("owner-only permissions", stderr)
            self.assertFalse(output.exists())



    def test_cli_rejects_symlinked_output_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.json"
            source.write_text(json.dumps(self.sample()), encoding="utf-8")
            source.chmod(0o600)
            private_dir = root / "private"
            private_dir.mkdir()
            private_dir.chmod(0o700)
            linked_dir = root / "linked"
            linked_dir.symlink_to(private_dir, target_is_directory=True)
            output = linked_dir / "corrected.json"
            code, stdout, stderr = self.invoke(source, output)
            self.assertEqual(code, 2)
            self.assertIn("symlinked directories", stderr)
            self.assertFalse((private_dir / "corrected.json").exists())



if __name__ == "__main__":
    unittest.main()
