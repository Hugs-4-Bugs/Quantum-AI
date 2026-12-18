import contextlib
import io
import sys
import unittest
from unittest.mock import patch

from quantum_ai.cli import main


class ProhibitedSideEffectCliTests(unittest.TestCase):
    def run_command(self, argv):
        output, error = io.StringIO(), io.StringIO()
        with (
            patch.object(sys, "argv", ["quantum-ai", *argv]),
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(error),
        ):
            code = main()
        return code, output.getvalue(), error.getvalue()

    def test_cli_has_no_mail_send_reply_forward_or_invite_commands(self):
        for argv in (
            ["mail", "send"],
            ["mail", "reply"],
            ["mail", "forward"],
            ["mail", "invite"],
        ):
            with self.subTest(argv=argv):
                with self.assertRaises(SystemExit) as caught:
                    self.run_command(argv)
                self.assertEqual(caught.exception.code, 2)

    def test_cli_has_no_calendar_create_update_delete_or_invite_commands(self):
        for argv in (
            ["calendar", "create"],
            ["calendar", "update"],
            ["calendar", "delete"],
            ["calendar", "invite"],
            ["google", "calendar-create"],
        ):
            with self.subTest(argv=argv):
                with self.assertRaises(SystemExit) as caught:
                    self.run_command(argv)
                self.assertEqual(caught.exception.code, 2)

    def test_report_export_is_a_local_file_operation_only(self):
        # Parser/CLI does not provide a send/share subcommand. Existing report
        # exporter is a local atomic file writer and is covered separately by
        # private-mode and no-overwrite tests.
        with self.assertRaises(SystemExit) as caught:
            self.run_command(["report", "send", "--input", "report.json"])
        self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
