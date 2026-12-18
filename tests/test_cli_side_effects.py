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


    def test_mail_and_calendar_connectors_expose_no_write_operations(self):
        from quantum_ai.mail_intelligence import HostingerReadOnlyMailbox
        from quantum_ai.google_calendar import GoogleCalendarSync
        forbidden_mail = {
            "send", "reply", "forward", "append", "store", "copy",
            "move", "delete", "set_flags", "mark_seen",
        }
        forbidden_calendar = {
            "insert_event", "create_event", "update_event", "patch_event",
            "delete_event", "send_invitation", "create", "update", "delete",
        }
        mail_methods = {
            name for name in dir(HostingerReadOnlyMailbox)
            if callable(getattr(HostingerReadOnlyMailbox, name, None))
        }
        calendar_methods = {
            name for name in dir(GoogleCalendarSync)
            if callable(getattr(GoogleCalendarSync, name, None))
        }
        self.assertTrue(forbidden_mail.isdisjoint(mail_methods))
        self.assertTrue(forbidden_calendar.isdisjoint(calendar_methods))



if __name__ == "__main__":
    unittest.main()
