import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from quantum_ai.vexa_compose_preflight import VexaComposePreflightError, verify_s3_identity_receipt


class VexaS3IdentityReceiptTests(unittest.TestCase):
    def test_receipt_is_downloaded_from_private_storage_endpoint_and_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            compose = Path(tmp) / "deploy" / "compose"
            compose.mkdir(parents=True)
            (compose / ".env").write_text(
                "BOT_S3_BUCKET=vexa\n"
                "BOT_USERDATA_S3_PATH=userdata/quantum-ai-google-account\n"
                "BOT_S3_ACCESS_KEY=scoped-access\n"
                "BOT_S3_SECRET_KEY=scoped-secret\n"
                "STORAGE_HOST_PORT=18900\n"
                "QUANTUM_GOOGLE_EXPECTED_EMAIL=mailtoprabhat72@gmail.com\n"
                "QUANTUM_GOOGLE_EXPECTED_SUB=google-subject-123\n"
                "QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION=profile-generation-1\n",
                encoding="utf-8",
            )
            calls = []
            def runner(command, **kwargs):
                calls.append((command, kwargs))
                return SimpleNamespace(returncode=0, stdout=json.dumps({"signed": "receipt"}), stderr="")
            identity = SimpleNamespace(
                email="mailtoprabhat72@gmail.com",
                subject="google-subject-123",
                profile_generation="profile-generation-1",
            )
            with patch("quantum_ai.vexa_identity.verify_identity_receipt", return_value=identity) as verify:
                result = verify_s3_identity_receipt(tmp, runner=runner)
        self.assertEqual(result.subject, "google-subject-123")
        self.assertEqual(calls[0][0][-2:], ["--endpoint-url", "http://127.0.0.1:18900"])
        self.assertEqual(calls[0][1]["env"]["AWS_ACCESS_KEY_ID"], "scoped-access")
        self.assertEqual(calls[0][1]["env"]["AWS_SECRET_ACCESS_KEY"], "scoped-secret")
        verify.assert_called_once_with(
            {"signed": "receipt"}, expected_email="mailtoprabhat72@gmail.com",
            expected_subject="google-subject-123", expected_profile_generation="profile-generation-1",
        )

    def test_missing_expected_subject_blocks_identity_preflight(self):
        with tempfile.TemporaryDirectory() as tmp:
            compose = Path(tmp) / "deploy" / "compose"
            compose.mkdir(parents=True)
            (compose / ".env").write_text(
                "QUANTUM_GOOGLE_EXPECTED_EMAIL=mailtoprabhat72@gmail.com\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(VexaComposePreflightError, "have not been provisioned"):
                verify_s3_identity_receipt(tmp, runner=lambda *a, **k: None)

    def test_wrong_expected_google_email_is_rejected_before_aws(self):
        with tempfile.TemporaryDirectory() as tmp:
            compose = Path(tmp) / "deploy" / "compose"
            compose.mkdir(parents=True)
            (compose / ".env").write_text(
                "QUANTUM_GOOGLE_EXPECTED_EMAIL=other@example.com\n"
                "QUANTUM_GOOGLE_EXPECTED_SUB=google-subject-123\n"
                "QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION=profile-generation-1\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(VexaComposePreflightError, "does not match"):
                verify_s3_identity_receipt(tmp, runner=lambda *a, **k: None)


if __name__ == "__main__":
    unittest.main()
