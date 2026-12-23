from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from quantum_ai.storage_migration import (
    StorageMigrationError,
    migrate_legacy_data,
    verify_app_group_migration,
)


class AppGroupMigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.group = self.root / "group-container"
        self.group.mkdir(mode=0o700)
        self.legacy_data = self.root / "legacy-data"
        self.legacy_config = self.root / "legacy-config"
        self.legacy_data.mkdir(mode=0o700)
        self.legacy_config.mkdir(mode=0o700)
        self.env = patch.dict(os.environ, {
            "QUANTUM_AI_APP_GROUP_CONTAINER": str(self.group),
            "QUANTUM_AI_REQUIRE_APP_GROUP": "1",
        }, clear=True)
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def _write_private(self, path: Path, payload: bytes):
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.write_bytes(payload)
        path.chmod(0o600)

    def test_copy_only_migration_copies_sqlite_json_config_and_reports(self):
        database = self.legacy_data / "calendar.sqlite3"
        with sqlite3.connect(database) as db:
            db.execute("CREATE TABLE events(event_id TEXT PRIMARY KEY, summary TEXT)")
            db.execute("INSERT INTO events VALUES('event-1','Existing meeting')")
        database.chmod(0o600)
        self._write_private(self.legacy_data / "audit.jsonl", b'{"event_type":"test"}\n')
        self._write_private(self.legacy_data / "active-roster.json", b'{"participants":[]}\n')
        self._write_private(self.legacy_config / "host-id", b"urn:uuid:existing-host\n")
        self._write_private(self.legacy_config / "chatgpt-client-id", b"oaiapp_existing\n")
        reports_root = self.legacy_data / "reports"
        reports_root.mkdir(mode=0o700)
        (reports_root / "meet-artifacts").mkdir(mode=0o700)
        report = reports_root / "meet-artifacts" / "private.json"
        self._write_private(report, b'{"status":"private"}\n')

        result = migrate_legacy_data(
            source_data_root=self.legacy_data,
            source_config_root=self.legacy_config,
        )
        self.assertEqual(result["status"], "complete")
        self.assertGreaterEqual(result["files_verified"], 6)

        copied_db = self.group / "Data" / "calendar.sqlite3"
        with sqlite3.connect(copied_db) as db:
            self.assertEqual(db.execute("SELECT summary FROM events WHERE event_id='event-1'").fetchone()[0],
                             "Existing meeting")
            self.assertEqual(db.execute("PRAGMA quick_check").fetchone()[0], "ok")
        self.assertEqual((self.group / "Data" / "audit.jsonl").read_bytes(), b'{"event_type":"test"}\n')
        self.assertEqual((self.group / "Config" / "host-id").read_bytes(), b"urn:uuid:existing-host\n")
        self.assertEqual((self.group / "Config" / "chatgpt-client-id").read_bytes(), b"oaiapp_existing\n")
        self.assertEqual((self.group / "Reports" / "meet-artifacts" / "private.json").read_bytes(),
                         b'{"status":"private"}\n')
        self.assertEqual(database.stat().st_mode & 0o777, 0o600)
        self.assertTrue(database.exists(), "legacy database must remain in place")
        self.assertTrue(report.exists(), "legacy report must remain in place")
        self.assertTrue((self.legacy_config / "host-id").exists(), "legacy config must remain in place")
        self.assertTrue((self.group / "Data" / "migration-manifest.json").is_file())
        self.assertEqual(verify_app_group_migration()["status"], "complete")

    def test_migration_is_idempotent_after_manifest_is_committed(self):
        self._write_private(self.legacy_data / "audit.jsonl", b"event\n")
        first = migrate_legacy_data(
            source_data_root=self.legacy_data,
            source_config_root=self.legacy_config,
        )
        second = migrate_legacy_data(
            source_data_root=self.legacy_data,
            source_config_root=self.legacy_config,
        )
        self.assertEqual(first["files_verified"], second["files_verified"])
        self.assertEqual((self.legacy_data / "audit.jsonl").read_bytes(), b"event\n")

    def test_existing_conflicting_destination_is_never_overwritten(self):
        self._write_private(self.legacy_data / "audit.jsonl", b"source\n")
        destination = self.group / "Data"
        destination.mkdir(mode=0o700)
        existing = destination / "audit.jsonl"
        existing.write_bytes(b"different\n")
        existing.chmod(0o600)
        with self.assertRaises(StorageMigrationError):
            migrate_legacy_data(
                source_data_root=self.legacy_data,
                source_config_root=self.legacy_config,
            )
        self.assertEqual(existing.read_bytes(), b"different\n")
        self.assertEqual((self.legacy_data / "audit.jsonl").read_bytes(), b"source\n")
        self.assertFalse((destination / "migration-manifest.json").exists())

    def test_symlinked_source_file_fails_without_following_it(self):
        outside = self.root / "outside-secret"
        outside.write_bytes(b"must-not-copy")
        outside.chmod(0o600)
        (self.legacy_data / "audit.jsonl").symlink_to(outside)
        with self.assertRaises(StorageMigrationError):
            migrate_legacy_data(
                source_data_root=self.legacy_data,
                source_config_root=self.legacy_config,
            )
        self.assertFalse((self.group / "Data" / "audit.jsonl").exists())
        self.assertEqual(outside.read_bytes(), b"must-not-copy")

    def test_manifest_verification_detects_changed_destination_file(self):
        self._write_private(self.legacy_data / "audit.jsonl", b"original\n")
        migrate_legacy_data(
            source_data_root=self.legacy_data,
            source_config_root=self.legacy_config,
        )
        destination = self.group / "Data" / "audit.jsonl"
        destination.write_bytes(b"tampered\n")
        destination.chmod(0o600)
        with self.assertRaises(StorageMigrationError):
            verify_app_group_migration()

    def test_read_only_shared_data_root_is_accepted_without_chmod(self):
        source = self.legacy_data / "audit.jsonl"
        self._write_private(source, b"event\\n")
        self.legacy_data.chmod(0o755)

        result = migrate_legacy_data(
            source_data_root=self.legacy_data,
            source_config_root=self.legacy_config,
        )

        self.assertEqual(result["status"], "complete")
        self.assertEqual(self.legacy_data.stat().st_mode & 0o777, 0o755)
        self.assertEqual(source.stat().st_mode & 0o777, 0o600)
        self.assertEqual((self.group / "Data" / "audit.jsonl").read_bytes(), b"event\\n")
        self.assertTrue(source.exists(), "legacy source must remain in place")

    def test_group_or_world_writable_data_root_is_rejected(self):
        source = self.legacy_data / "audit.jsonl"
        self._write_private(source, b"event\\n")
        self.legacy_data.chmod(0o775)

        with self.assertRaisesRegex(
            StorageMigrationError, "must not be writable by group or others"
        ):
            migrate_legacy_data(
                source_data_root=self.legacy_data,
                source_config_root=self.legacy_config,
            )

        self.assertEqual(self.legacy_data.stat().st_mode & 0o777, 0o775)
        self.assertTrue(source.exists())
        self.assertFalse((self.group / "Data" / "audit.jsonl").exists())

    def test_config_root_still_requires_owner_only_permissions(self):
        self._write_private(self.legacy_data / "audit.jsonl", b"event\\n")
        self.legacy_config.chmod(0o755)

        with self.assertRaisesRegex(
            StorageMigrationError, "Legacy config directory must have owner-only permissions"
        ):
            migrate_legacy_data(
                source_data_root=self.legacy_data,
                source_config_root=self.legacy_config,
            )

        self.assertFalse((self.group / "Data" / "audit.jsonl").exists())

    def test_missing_legacy_directories_produce_explicit_empty_migration_receipt(self):
        missing_data = self.root / "no-data"
        missing_config = self.root / "no-config"
        result = migrate_legacy_data(
            source_data_root=missing_data,
            source_config_root=missing_config,
        )
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["files_verified"], 0)
        manifest = json.loads((self.group / "Data" / "migration-manifest.json").read_text())
        self.assertEqual(manifest["entries"], [])


if __name__ == "__main__":
    unittest.main()
