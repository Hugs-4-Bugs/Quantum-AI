import json
import os
import stat
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from quantum_ai.participant_roster_state import ParticipantRosterStateStore, preserve_confirmed_attribution


class ParticipantRosterStateStoreTests(unittest.TestCase):
    def test_publish_exposes_only_sanitized_active_roster_and_private_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state" / "active-roster.json"
            store = ParticipantRosterStateStore(path)
            store.publish("session-1", "Client discovery", ({
                "participant_resource_name": "conferenceRecords/abc/participants/p1",
                "display_label": " Client ",
                "identity_kind": "signed_in_user",
                "google_user_resource_id": "users/client",
                "identity_verified": True,
                "extra_secret": "must-not-be-written",
            },))
            snapshot = store.snapshot()
            self.assertTrue(snapshot["active"])
            self.assertEqual(snapshot["meeting_title"], "Client discovery")
            self.assertEqual(snapshot["participants"], [{
                "display_label": "Client",
                "identity_kind": "signed_in_user",
                "signed_in_user_resource_present": True,
                "speaker_attribution_confirmed": False,
                "attribution_basis": None,
            }])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
            raw = path.read_text(encoding="utf-8")
            self.assertNotIn("users/client", raw)
            self.assertNotIn("must-not-be-written", raw)
            self.assertNotIn("session-1", json.dumps(snapshot))

    def test_clear_only_removes_matching_capture_session(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state" / "active-roster.json"
            store = ParticipantRosterStateStore(path)
            store.publish("session-1", "Client discovery", ())
            store.clear("other-session")
            self.assertTrue(store.snapshot()["active"])
            store.clear("session-1")
            self.assertFalse(store.snapshot()["active"])
            self.assertFalse(path.exists())

    def test_stale_snapshot_expires_and_is_unlinked(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state" / "active-roster.json"
            path.parent.mkdir(mode=0o700)
            payload = {
                "session_id": "session-1",
                "meeting_title": "Stale meeting",
                "observed_at": (datetime.now(timezone.utc) - timedelta(seconds=120)).isoformat(),
                "participants": [],
            }
            path.write_text(json.dumps(payload), encoding="utf-8")
            path.chmod(0o600)
            snapshot = ParticipantRosterStateStore(path).snapshot()
            self.assertFalse(snapshot["active"])
            self.assertFalse(path.exists())

    def test_symlink_state_file_is_not_followed(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory) / "state"
            parent.mkdir(mode=0o700)
            target = parent / "target.json"
            target.write_text("{}", encoding="utf-8")
            target.chmod(0o600)
            link = parent / "active-roster.json"
            link.symlink_to(target)
            store = ParticipantRosterStateStore(link)
            with self.assertRaisesRegex(RuntimeError, "symlink"):
                store.publish("session-1", "Meeting", ())
            self.assertEqual(target.read_text(encoding="utf-8"), "{}")

    def test_non_private_directory_is_rejected_for_publish(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory) / "shared"
            parent.mkdir(mode=0o755)
            parent.chmod(0o755)
            store = ParticipantRosterStateStore(parent / "active-roster.json")
            with self.assertRaisesRegex(RuntimeError, "owner-only permissions"):
                store.publish("session-1", "Meeting", ())


    def test_founder_confirmation_survives_platform_roster_refresh(self):
        original = ({
            "participant_resource_name": "conferenceRecords/abc/participants/p1",
            "display_label": "Founder",
            "identity_kind": "signed_in_user",
        },)
        refreshed = ({
            "participant_resource_name": "conferenceRecords/abc/participants/p1",
            "display_label": "Founder (renamed)",
            "identity_kind": "signed_in_user",
        }, {
            "participant_resource_name": "conferenceRecords/abc/participants/p2",
            "display_label": "Client",
            "identity_kind": "signed_in_user",
        })
        preserved = preserve_confirmed_attribution(
            refreshed, {"conferenceRecords/abc/participants/p1"}
        )
        self.assertTrue(preserved[0]["speaker_attribution_confirmed"])
        self.assertEqual(preserved[0]["attribution_basis"], "founder_live_confirmation")
        self.assertNotIn("speaker_attribution_confirmed", preserved[1])


if __name__ == "__main__":
    unittest.main()
