import io
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from quantum_ai.cli import main
from quantum_ai.dashboard import LocalDashboardServer


class DashboardCliSecurityTests(unittest.TestCase):
    def test_dashboard_command_fails_closed_without_starting_http_server(self):
        error = io.StringIO()

        with (
            patch.object(
                sys,
                "argv",
                ["quantum-ai", "dashboard", "--port", "8765"],
            ),
            patch("quantum_ai.dashboard.LocalDashboardServer") as server_class,
            patch("sys.stderr", error),
        ):
            result = main()

        self.assertEqual(result, 2)
        server_class.assert_not_called()
        self.assertIn("same-UID callers", error.getvalue())
        self.assertIn("native dashboard", error.getvalue())

    def test_direct_legacy_server_call_fails_without_opening_listener(self):
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]

        with tempfile.TemporaryDirectory() as tmp:
            with patch(
                "quantum_ai.dashboard.mailbox_settings_from_vault",
                return_value={
                    "mailbox": "test@example.invalid",
                    "username": "test",
                },
            ):
                server = LocalDashboardServer(
                    mail_monitor=object(),
                    meeting_registry=object(),
                    attendance_store=object(),
                    calendar_db_path=Path(tmp) / "calendar.sqlite3",
                    reports_dir=Path(tmp) / "reports",
                    mailbox="test@example.invalid",
                    port=port,
                )

            with self.assertRaisesRegex(
                RuntimeError,
                "legacy dashboard HTTP server is disabled",
            ):
                server.serve_forever()

        with socket.socket() as probe:
            probe.settimeout(0.2)
            self.assertNotEqual(
                probe.connect_ex(("127.0.0.1", port)),
                0,
                "Retired dashboard unexpectedly opened a TCP listener",
            )


if __name__ == "__main__":
    unittest.main()