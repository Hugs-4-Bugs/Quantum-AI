import os
import plistlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
INSTALLER = REPO_ROOT / "scripts" / "install-quantum-ai-monitor-launch-agent.sh"


class LaunchAgentInstallerTests(unittest.TestCase):
    @staticmethod
    def _write_cli(path):
        path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        path.chmod(0o755)

    @staticmethod
    def _link_python(path):
        path.symlink_to(sys.executable)

    def run_installer(self, directory, *, existing=()):
        home = Path(directory)
        bin_dir = home / "bin"
        bin_dir.mkdir()
        fake_binary = bin_dir / "quantum-ai"
        self._write_cli(fake_binary)
        self._link_python(bin_dir / "python")
        fake_launchctl = bin_dir / "launchctl"
        fake_launchctl.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        fake_launchctl.chmod(0o755)
        for relative in existing:
            target = home / "Library" / "LaunchAgents" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("founder-owned-existing-content", encoding="utf-8")
            target.chmod(0o600)
        env = {
            **os.environ,
            "HOME": str(home),
            "PATH": str(bin_dir) + os.pathsep + os.environ.get("PATH", ""),
        }
        result = subprocess.run(
            ["sh", str(INSTALLER)], env=env, text=True,
            capture_output=True, check=False,
        )
        return result, home, fake_binary

    def test_installer_generates_read_only_hourly_monitor_and_loopback_dashboard_plists(self):
        with tempfile.TemporaryDirectory() as directory:
            result, home, binary = self.run_installer(directory)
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
            self.assertTrue((home / "Library" / "Logs" / "Quantum-AI").is_dir())

    def test_installer_refuses_to_overwrite_existing_launchagent_and_preserves_it(self):
        with tempfile.TemporaryDirectory() as directory:
            existing = "com.paragonel.quantum-ai.monitor.plist"
            result, home, _ = self.run_installer(directory, existing=(existing,))
            preserved = home / "Library" / "LaunchAgents" / existing
            self.assertEqual(result.returncode, 2)
            self.assertEqual(preserved.read_text(encoding="utf-8"), "founder-owned-existing-content")

    def test_installer_rolls_back_first_plist_if_second_creation_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            bin_dir = home / "bin"
            bin_dir.mkdir()
            fake_binary = bin_dir / "quantum-ai"
            self._write_cli(fake_binary)
            fake_python = bin_dir / "python"
            fake_python.write_text(
                "#!/usr/bin/env python3\n"
                "import os, sys\n"
                "if sys.argv[1:] == ['-']:\n"
                "    os.mkdir(os.environ['QUANTUM_DASHBOARD_PLIST'])\n"
                "    exec(compile(sys.stdin.read(), '<plist-generator>', 'exec'), {'__name__': '__main__'})\n"
                "else:\n"
                "    os.execv(sys.executable, [sys.executable, *sys.argv[1:]])\n",
                encoding="utf-8",
            )
            fake_python.chmod(0o755)
            fake_launchctl = bin_dir / "launchctl"
            fake_launchctl.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            fake_launchctl.chmod(0o755)
            env = {
                **os.environ,
                "HOME": str(home),
                "PATH": str(bin_dir) + os.pathsep + os.environ.get("PATH", ""),
            }
            result = subprocess.run(
                ["sh", str(INSTALLER)], env=env, text=True,
                capture_output=True, check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            agents = home / "Library" / "LaunchAgents"
            monitor = agents / "com.paragonel.quantum-ai.monitor.plist"
            dashboard = agents / "com.paragonel.quantum-ai.dashboard.plist"
            self.assertFalse(monitor.exists())
            # The directory simulates a file created by another process after
            # the installer's initial existence check. It must not be deleted.
            self.assertTrue(dashboard.is_dir())

    def test_installer_finds_repo_virtualenv_without_activated_path(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            repo = home / "checkout"
            (repo / "scripts").mkdir(parents=True)
            (repo / ".venv" / "bin").mkdir(parents=True)
            installer = repo / "scripts" / "install-quantum-ai-monitor-launch-agent.sh"
            installer.write_text(INSTALLER.read_text(encoding="utf-8"), encoding="utf-8")
            fake_binary = repo / ".venv" / "bin" / "quantum-ai"
            self._write_cli(fake_binary)
            self._link_python(repo / ".venv" / "bin" / "python")
            bin_dir = home / "bin"
            bin_dir.mkdir()
            fake_launchctl = bin_dir / "launchctl"
            fake_launchctl.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            fake_launchctl.chmod(0o755)
            env = {**os.environ, "HOME": str(home), "PATH": str(bin_dir) + os.pathsep + "/usr/bin:/bin"}
            result = subprocess.run([ "sh", str(installer) ], env=env, text=True, capture_output=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            monitor = plistlib.loads((home / "Library/LaunchAgents/com.paragonel.quantum-ai.monitor.plist").read_bytes())
            self.assertEqual(monitor["ProgramArguments"][0], str(fake_binary))

    def test_installer_uses_repo_virtualenv_when_quantum_ai_is_not_on_path(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            repo = home / "checkout"
            (repo / "scripts").mkdir(parents=True)
            (repo / ".venv" / "bin").mkdir(parents=True)
            installer = repo / "scripts" / "install-quantum-ai-monitor-launch-agent.sh"
            installer.write_text(INSTALLER.read_text(encoding="utf-8"), encoding="utf-8")
            fake_binary = repo / ".venv" / "bin" / "quantum-ai"
            self._write_cli(fake_binary)
            self._link_python(repo / ".venv" / "bin" / "python")
            bin_dir = home / "bin"
            bin_dir.mkdir()
            fake_launchctl = bin_dir / "launchctl"
            fake_launchctl.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            fake_launchctl.chmod(0o755)
            env = {
                **os.environ,
                "HOME": str(home),
                "PATH": str(bin_dir) + os.pathsep + "/usr/bin:/bin",
            }
            result = subprocess.run(
                ["sh", str(installer)], env=env, text=True,
                capture_output=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            monitor = plistlib.loads(
                (home / "Library/LaunchAgents/com.paragonel.quantum-ai.monitor.plist").read_bytes()
            )
            dashboard = plistlib.loads(
                (home / "Library/LaunchAgents/com.paragonel.quantum-ai.dashboard.plist").read_bytes()
            )
            self.assertEqual(monitor["ProgramArguments"][0], str(fake_binary))
            self.assertEqual(dashboard["ProgramArguments"][0], str(fake_binary))

    def test_installer_fails_clearly_when_cli_and_repo_virtualenv_are_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            repo = home / "checkout"
            (repo / "scripts").mkdir(parents=True)
            installer = repo / "scripts" / "install-quantum-ai-monitor-launch-agent.sh"
            installer.write_text(INSTALLER.read_text(encoding="utf-8"), encoding="utf-8")
            env = {**os.environ, "HOME": str(home), "PATH": "/usr/bin:/bin"}
            result = subprocess.run(
                ["sh", str(installer)], env=env, text=True,
                capture_output=True, check=False,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("bootstrap-macos.sh", result.stderr)


    def test_installer_rolls_back_monitor_when_dashboard_bootstrap_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            bin_dir = home / "bin"
            bin_dir.mkdir()
            fake_binary = bin_dir / "quantum-ai"
            self._write_cli(fake_binary)
            self._link_python(bin_dir / "python")
            fake_launchctl = bin_dir / "launchctl"
            fake_launchctl.write_text(
                "#!/bin/sh\\n"
                "echo \\"$*\\" >> \\"$HOME/launchctl.calls\\"\\n"
                "if [ \\"$1\\" = bootstrap ]; then\\n"
                "  count=0\\n"
                "  [ ! -f \\"$HOME/bootstrap.count\\" ] || count=\\$(cat \\"$HOME/bootstrap.count\\")\\n"
                "  count=\\$((count + 1))\\n"
                "  echo \\"$count\\" > \\"$HOME/bootstrap.count\\"\\n"
                "  [ \\"$count\\" -ne 2 ] || exit 1\\n"
                "fi\\n"
                "exit 0\\n",
                encoding="utf-8",
            )
            fake_launchctl.chmod(0o755)
            env = {
                **os.environ,
                "HOME": str(home),
                "PATH": str(bin_dir) + os.pathsep + os.environ.get("PATH", ""),
            }
            result = subprocess.run(
                ["sh", str(INSTALLER)], env=env, text=True,
                capture_output=True, check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            calls = (home / "launchctl.calls").read_text(encoding="utf-8")
            monitor = home / "Library/LaunchAgents/com.paragonel.quantum-ai.monitor.plist"
            dashboard = home / "Library/LaunchAgents/com.paragonel.quantum-ai.dashboard.plist"
            self.assertIn(f"bootstrap gui/{os.getuid()} {monitor}", calls)
            self.assertIn(f"bootstrap gui/{os.getuid()} {dashboard}", calls)
            self.assertIn(f"bootout gui/{os.getuid()} {monitor}", calls)
            self.assertNotIn(f"bootout gui/{os.getuid()} {dashboard}", calls)

if __name__ == "__main__":
    unittest.main()
