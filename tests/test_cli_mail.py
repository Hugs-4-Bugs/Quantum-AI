import contextlib, io, os, sys, unittest
from unittest.mock import patch
from quantum_ai.cli import main


class MailCliTests(unittest.TestCase):
    def test_mail_status_does_not_connect_or_print_password(self):
        output = io.StringIO()
        with patch.dict(os.environ, {"QUANTUM_MAIL_IMAP_PASSWORD": "secret-value"}), \
             patch.object(sys, "argv", ["quantum-ai", "mail", "status"]), \
             contextlib.redirect_stdout(output):
            result = main()
        self.assertEqual(result, 0)
        self.assertNotIn("secret-value", output.getvalue())
        self.assertIn("read-only EXAMINE", output.getvalue())


if __name__ == "__main__":
    unittest.main()
