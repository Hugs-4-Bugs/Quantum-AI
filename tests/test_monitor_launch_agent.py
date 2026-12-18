import os
import plistlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[1]
INSTALLER = REPO_ROOT / "scripts" / "install-quantum-ai-monitor-launch-agent.sh"


class LaunchAgentInstallerTests(unittest.TestCase):
    def run_installer(self, directory, *, existing=()):
        home = Path(directory)
        bin_dir = home / "bin"
        bin_dir.mkdir()
        fake_binary = bin_dir / "quantum-ai"
        fake_binary.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        fake_binary.chmod(0o755)
        for relative in existing:
            target = home / "Library" / "LaunchAgents" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("founder-owned-existing-content", encoding="utf-8")
        env = {
            **os.environ,
            "HOME": str(home),
            "PATH": str(bin_dir) + os.pathsep + os.environ.get("PATH", ""),
        }
        with patch("subprocess.run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, "", "")
            result = subprocess.run(
                ["sh", str(INSTALLER)], env=env, text=True,
                capture_output=True, check=False,
            )
        return result, run, home, fake_binary

    def test_installer_generates_read_only_hourly_monitor_and_loopback_dashboard_plists(self):
        with tempfile.TemporaryDirectory() as directory:
            result, run, home, binary = self.run_installer(directory)
            self.assertEqual(result.returncode, 0, result.stderr)
            agents = home / "Library" / "LaunchAgents"
            monitor_path = agents / "com.paragonel.quantum-ai.monitor.plist"
            dashboard_path = agents / "com.paragonel.quantum-ai.dashboard.plist"
            monitor = plistlib.loads(monitor_path.read_bytes())
            dashboard = plistlib.loads(dashboard_path.read_bytes())
            self.assertEqual(monitor["ProgramArguments"], [str(binary), "monitor", "once"])
            self.assertEqual(monitor["StartInterval"], 3600)
            self.assertTrue(monitor["RunAtLoad"])
            self.assertEqual(dashboard["ProgramArguments"], [str(binary), "dashboard", "--port", "8765"])
            self.assertTrue(dashboard["RunAtLoad"])
            self.assertEqual(monitor_path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(dashboard_path.stat().st_mode & 0o777, 0o600)
            self.assertEqual((home / "Library" / "Logs" / "Quantum-AI").is_dir(), True)

    def test_installer_refuses_to_overwrite_existing_launchagent_and_preserves_it(self):
        with tempfile.TemporaryDirectory() as directory:
            existing = "com.paragonel.quantum-ai.monitor.plist"
            result, run, home, _ = self.run_installer(directory, existing=(existing,))
            preserved = home / "Library" / "LaunchAgents" / existing
            self.assertEqual(result.returncode, 2)
            self.assertEqual(preserved.read_text(encoding="utf-8"), "founder-owned-existing-content")
            run.assert_not_called()

    def test_installer_requires_quantum_ai_on_path(self):
        with tempfile.TemporaryDirectory() as directory:
            env = {**os.environ, "HOME": directory, "PATH": "/usr/bin:/bin"}
            result = subprocess.run(
                ["sh", str(INSTALLER)], env=env, text=True,
                capture_output=True, check=False,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("not on PATH", result.stderr)


if __name__ == "__main__":
    unittest.main()
