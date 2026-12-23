from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from quantum_ai.storage import (
    StorageConfigurationError,
    config_dir,
    data_dir,
    data_path,
    reports_dir,
)


class ProtectedStoragePathTests(unittest.TestCase):
    def test_legacy_cli_paths_remain_compatible_without_app_bundle_mode(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(data_dir(create=False), Path.home() / ".local/share/quantum-ai")
            self.assertEqual(config_dir(create=False), Path.home() / ".config/quantum-ai")
            self.assertEqual(reports_dir(create=False), Path.home() / ".local/share/quantum-ai/reports")

    def test_bundled_paths_are_created_inside_app_group_with_owner_only_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "group-container"
            root.mkdir(mode=0o700)
            canonical_root = root.resolve(strict=True)
            with patch.dict(os.environ, {
                "QUANTUM_AI_APP_GROUP_CONTAINER": str(root),
                "QUANTUM_AI_REQUIRE_APP_GROUP": "1",
                "QUANTUM_REPORTS_DIR": str(root / "Reports"),
            }, clear=True):
                expected = {
                    data_dir(): canonical_root / "Data",
                    config_dir(): canonical_root / "Config",
                    reports_dir(): canonical_root / "Reports",
                }
                for actual, wanted in expected.items():
                    self.assertEqual(actual, wanted)
                    self.assertTrue(actual.is_dir())
                    self.assertEqual(actual.stat().st_mode & 0o777, 0o700)
                self.assertEqual(data_path("calendar.sqlite3"), canonical_root / "Data" / "calendar.sqlite3")

    def test_bundled_reports_override_cannot_escape_app_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "group-container"
            outside = base / "outside-reports"
            root.mkdir(mode=0o700)
            outside.mkdir(mode=0o700)
            root.chmod(0o700)
            outside.chmod(0o700)

            with patch.dict(os.environ, {
                "QUANTUM_AI_APP_GROUP_CONTAINER": str(root),
                "QUANTUM_AI_REQUIRE_APP_GROUP": "1",
                "QUANTUM_REPORTS_DIR": str(outside),
            }, clear=True):
                with self.assertRaises(StorageConfigurationError):
                    reports_dir()

    def test_required_mode_fails_closed_when_host_does_not_supply_group_container(self):
        with patch.dict(os.environ, {"QUANTUM_AI_REQUIRE_APP_GROUP": "1"}, clear=True):
            with self.assertRaises(StorageConfigurationError):
                data_dir()

    def test_app_group_path_must_be_absolute_and_real_directory(self):
        with patch.dict(os.environ, {
            "QUANTUM_AI_APP_GROUP_CONTAINER": "relative/group",
            "QUANTUM_AI_REQUIRE_APP_GROUP": "1",
        }, clear=True):
            with self.assertRaises(StorageConfigurationError):
                data_dir()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "group-link"
            target = Path(tmp) / "real-group"
            target.mkdir()
            root.symlink_to(target, target_is_directory=True)
            with patch.dict(os.environ, {
                "QUANTUM_AI_APP_GROUP_CONTAINER": str(root),
                "QUANTUM_AI_REQUIRE_APP_GROUP": "1",
            }, clear=True):
                with self.assertRaises(StorageConfigurationError):
                    data_dir()

    def test_existing_symlinked_storage_child_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "group-container"
            root.mkdir()
            target = Path(tmp) / "outside"
            target.mkdir()
            (root / "Data").symlink_to(target, target_is_directory=True)
            with patch.dict(os.environ, {
                "QUANTUM_AI_APP_GROUP_CONTAINER": str(root),
                "QUANTUM_AI_REQUIRE_APP_GROUP": "1",
            }, clear=True):
                with self.assertRaises(StorageConfigurationError):
                    data_dir()


if __name__ == "__main__":
    unittest.main()
