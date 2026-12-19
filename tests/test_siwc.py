import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from quantum_ai.siwc import (
    build_authorization_url,
    parse_callback_query,
    REQUIRED_SCOPE,
    SIWCError,
    _secure_config_dir,
    get_host_id,
    _write_private_metadata,
    _read_private_metadata,
    OAuthResult,
    _save_credentials,
)


class SIWCTests(unittest.TestCase):
    def test_secure_config_dir_rejects_symlinked_home_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            real_home = Path(tmp) / "real-home"
            real_home.mkdir(mode=0o700)
            linked_home = Path(tmp) / "linked-home"
            linked_home.symlink_to(real_home, target_is_directory=True)
            with patch("quantum_ai.siwc.Path.home", return_value=linked_home):
                with self.assertRaisesRegex(SIWCError, "symlink"):
                    _secure_config_dir()
            self.assertFalse((real_home / ".config").exists())

    def test_secure_config_dir_rejects_group_world_writable_config_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            config = home / ".config"
            config.mkdir(parents=True)
            config.chmod(0o777)
            with patch("quantum_ai.siwc.Path.home", return_value=home):
                with self.assertRaisesRegex(SIWCError, "group/world-writable"):
                    _secure_config_dir()
            self.assertFalse((config / "quantum-ai").exists())

    def test_secure_config_dir_rejects_group_world_writable_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            home.mkdir(mode=0o700)
            home.chmod(0o777)
            with patch("quantum_ai.siwc.Path.home", return_value=home):
                with self.assertRaisesRegex(SIWCError, "Home directory"):
                    _secure_config_dir()
            self.assertFalse((home / ".config").exists())

    def test_secure_config_dir_opens_app_directory_with_private_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            home.mkdir(mode=0o755)
            with patch("quantum_ai.siwc.Path.home", return_value=home):
                result = _secure_config_dir()
            self.assertEqual(result, home / ".config" / "quantum-ai")
            self.assertEqual(stat.S_IMODE(result.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE((home / ".config").stat().st_mode), 0o700)

    def test_secure_config_dir_rejects_symlinked_app_directory_without_chmodding_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            config = home / ".config"
            config.mkdir(parents=True)
            target = Path(tmp) / "target"
            target.mkdir(mode=0o755)
            target.chmod(0o755)
            (config / "quantum-ai").symlink_to(target, target_is_directory=True)
            with patch("quantum_ai.siwc.Path.home", return_value=home):
                with self.assertRaisesRegex(SIWCError, "symlink"):
                    _secure_config_dir()
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o755)

    def test_secure_config_dir_rejects_symlinked_config_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            home.mkdir()
            target = Path(tmp) / "external-config"
            target.mkdir()
            (home / ".config").symlink_to(target, target_is_directory=True)
            with patch("quantum_ai.siwc.Path.home", return_value=home):
                with self.assertRaisesRegex(SIWCError, "symlink"):
                    _secure_config_dir()

    def test_host_id_reader_rejects_symlink_without_reading_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            config = home / ".config" / "quantum-ai"
            config.mkdir(parents=True, mode=0o700)
            outside = Path(tmp) / "outside"
            outside.write_text("urn:uuid:attacker-controlled\n", encoding="utf-8")
            (config / "host-id").symlink_to(outside)
            with patch("quantum_ai.siwc.Path.home", return_value=home):
                with self.assertRaisesRegex(SIWCError, "symlink"):
                    get_host_id()

    def test_private_metadata_writer_uses_unique_exclusive_temp_and_never_follows_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "outside"
            target.write_text("preserve-me\n", encoding="utf-8")
            reference = root / "chatgpt-client-id"
            attack_temp = root / ".chatgpt-client-id.attack.tmp"
            attack_temp.symlink_to(target)
            from quantum_ai import siwc
            with patch.object(siwc.secrets, "token_hex", side_effect=["attack", "safe"]):
                _write_private_metadata(reference, "oaiapp_example")
            self.assertEqual(target.read_text(encoding="utf-8"), "preserve-me\n")
            self.assertEqual(reference.read_text(encoding="utf-8"), "oaiapp_example\n")
            self.assertEqual(stat.S_IMODE(reference.stat().st_mode), 0o600)
            self.assertTrue(attack_temp.is_symlink())

    def test_private_metadata_reader_rejects_symlink_and_shared_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "target"
            target.write_text("oaiapp_example\n", encoding="utf-8")
            link = root / "link"
            link.symlink_to(target)
            with self.assertRaisesRegex(SIWCError, "symlink"):
                _read_private_metadata(link, label="test reference")
            target.chmod(0o644)
            with self.assertRaisesRegex(SIWCError, "owner-only"):
                _read_private_metadata(target, label="test reference")

    def test_save_credentials_refuses_unapproved_backend_before_any_vault_read(self):
        result = OAuthResult(
            client_id="oaiapp_unapproved-read",
            subject="subject",
            email="founder@example.invalid",
            scopes=(REQUIRED_SCOPE,),
            access_token="access",
            refresh_token="refresh",
            id_token="id",
            expires_at=1234567890,
        )
        with (
            patch("quantum_ai.siwc._assert_secure_keyring", side_effect=RuntimeError("backend changed")),
            patch("quantum_ai.siwc.keyring.get_password") as get_password,
            patch("quantum_ai.siwc.keyring.set_password") as set_password,
        ):
            with self.assertRaisesRegex(SIWCError, "inspect the existing"):
                _save_credentials(result, "urn:uuid:test")
        get_password.assert_not_called()
        set_password.assert_not_called()

    def test_save_credentials_revalidates_backend_before_vault_write(self):
        result = OAuthResult(
            client_id="oaiapp_backend-changed",
            subject="subject",
            email="founder@example.invalid",
            scopes=(REQUIRED_SCOPE,),
            access_token="access",
            refresh_token="refresh",
            id_token="id",
            expires_at=1234567890,
        )
        with (
            patch(
                "quantum_ai.siwc._assert_secure_keyring",
                side_effect=[None, None, RuntimeError("backend changed after lookup")],
            ) as guard,
            patch("quantum_ai.siwc._client_id_path", return_value=Path("/private/reference")),
            patch("quantum_ai.siwc.keyring.get_password", return_value=None) as get_password,
            patch("quantum_ai.siwc.keyring.set_password") as set_password,
        ):
            with self.assertRaisesRegex(SIWCError, "store credentials"):
                _save_credentials(result, "urn:uuid:test")
        self.assertEqual(guard.call_count, 3)
        get_password.assert_called_once()
        set_password.assert_not_called()

    def test_refresh_refuses_backend_change_before_persisting_rotated_tokens(self):
        from quantum_ai.siwc import refresh_credentials

        current = {
            "client_id": "oaiapp_refresh",
            "subject": "subject",
            "email": "founder@example.invalid",
            "scopes": [REQUIRED_SCOPE],
            "access_token": "old-access",
            "refresh_token": "old-refresh",
            "id_token": "old-id",
        }
        payload = {
            "access_token": "new-access",
            "refresh_token": "new-refresh",
            "id_token": "new-id",
            "expires_in": 3600,
            "scope": REQUIRED_SCOPE,
        }
        with (
            patch("quantum_ai.siwc.load_credentials", return_value=current),
            patch("quantum_ai.siwc._post_form", return_value=payload),
            patch("quantum_ai.siwc._assert_secure_keyring", side_effect=RuntimeError("backend changed")),
            patch("quantum_ai.siwc.keyring.set_password") as set_password,
        ):
            with self.assertRaisesRegex(SIWCError, "persist refreshed credentials"):
                refresh_credentials("oaiapp_refresh")
        set_password.assert_not_called()

    def test_save_credentials_uses_owner_private_atomic_metadata_writer(self):
        with tempfile.TemporaryDirectory() as tmp:
            reference = Path(tmp) / "chatgpt-client-id"
            result = OAuthResult(
                client_id="oaiapp_test-issued-id",
                subject="subject",
                email="founder@example.invalid",
                scopes=(REQUIRED_SCOPE,),
                access_token="access",
                refresh_token="refresh",
                id_token="id",
                expires_at=1234567890,
            )
            from quantum_ai import siwc
            with (
                patch("quantum_ai.siwc._assert_secure_keyring"),
                patch("quantum_ai.siwc._client_id_path", return_value=reference),
                patch("quantum_ai.siwc.keyring.get_password", return_value=None),
                patch("quantum_ai.siwc.keyring.set_password") as set_password,
            ):
                _save_credentials(result, "urn:uuid:test")
            set_password.assert_called_once()
            self.assertEqual(reference.read_text(encoding="utf-8"), "oaiapp_test-issued-id\n")
            self.assertEqual(stat.S_IMODE(reference.stat().st_mode), 0o600)

    def test_save_credentials_rolls_back_vault_entry_if_pointer_write_fails(self):
        result = OAuthResult(
            client_id="oaiapp_rollback-id",
            subject="subject",
            email="founder@example.invalid",
            scopes=(REQUIRED_SCOPE,),
            access_token="access",
            refresh_token="refresh",
            id_token="id",
            expires_at=1234567890,
        )
        from quantum_ai import siwc
        with (
            patch("quantum_ai.siwc._assert_secure_keyring"),
            patch("quantum_ai.siwc._client_id_path", return_value=Path("/private/reference")),
            patch("quantum_ai.siwc.keyring.get_password", return_value=None),
            patch("quantum_ai.siwc.keyring.set_password") as set_password,
            patch("quantum_ai.siwc._read_private_metadata", return_value=None),
            patch("quantum_ai.siwc._write_private_metadata", side_effect=OSError("disk failure")),
            patch("quantum_ai.siwc.keyring.delete_password") as delete_password,
        ):
            with self.assertRaisesRegex(SIWCError, "restored where possible"):
                _save_credentials(result, "urn:uuid:test")
        set_password.assert_called_once()
        delete_password.assert_called_once_with(siwc.SERVICE_NAME, result.client_id)

    def test_save_credentials_restores_existing_vault_entry_if_pointer_write_fails(self):
        result = OAuthResult(
            client_id="oaiapp_existing-id",
            subject="new-subject",
            email="new@example.invalid",
            scopes=(REQUIRED_SCOPE,),
            access_token="new-access",
            refresh_token="new-refresh",
            id_token="new-id",
            expires_at=1234567890,
        )
        previous_raw = '{"client_id":"oaiapp_existing-id","access_token":"old-access"}'
        from quantum_ai import siwc
        with (
            patch("quantum_ai.siwc._assert_secure_keyring"),
            patch("quantum_ai.siwc._client_id_path", return_value=Path("/private/reference")),
            patch("quantum_ai.siwc.keyring.get_password", return_value=previous_raw),
            patch("quantum_ai.siwc.keyring.set_password") as set_password,
            patch("quantum_ai.siwc._read_private_metadata", return_value="oaiapp_previous-id"),
            patch("quantum_ai.siwc._write_private_metadata", side_effect=OSError("disk failure")),
            patch("quantum_ai.siwc.keyring.delete_password") as delete_password,
        ):
            with self.assertRaisesRegex(SIWCError, "previous vault entry was restored"):
                _save_credentials(result, "urn:uuid:test")
        self.assertEqual(set_password.call_count, 2)
        self.assertEqual(set_password.call_args_list[1].args, (siwc.SERVICE_NAME, result.client_id, previous_raw))
        delete_password.assert_not_called()

    def test_save_credentials_preserves_new_vault_entry_if_pointer_replace_may_have_committed(self):
        result = OAuthResult(
            client_id="oaiapp_committed-pointer",
            subject="subject",
            email="founder@example.invalid",
            scopes=(REQUIRED_SCOPE,),
            access_token="access",
            refresh_token="refresh",
            id_token="id",
            expires_at=1234567890,
        )
        from quantum_ai import siwc
        with (
            patch("quantum_ai.siwc._assert_secure_keyring"),
            patch("quantum_ai.siwc._client_id_path", return_value=Path("/private/reference")),
            patch("quantum_ai.siwc.keyring.get_password", return_value=None),
            patch("quantum_ai.siwc.keyring.set_password") as set_password,
            patch("quantum_ai.siwc._read_private_metadata", return_value=result.client_id),
            patch("quantum_ai.siwc._write_private_metadata", side_effect=OSError("directory fsync failed after replace")),
            patch("quantum_ai.siwc.keyring.delete_password") as delete_password,
        ):
            with self.assertRaisesRegex(SIWCError, "new vault entry was retained"):
                _save_credentials(result, "urn:uuid:test")
        set_password.assert_called_once()
        delete_password.assert_not_called()

    def test_save_credentials_preserves_new_vault_entry_if_pointer_commit_state_is_unknown(self):
        result = OAuthResult(
            client_id="oaiapp_unknown-pointer-state",
            subject="subject",
            email="founder@example.invalid",
            scopes=(REQUIRED_SCOPE,),
            access_token="access",
            refresh_token="refresh",
            id_token="id",
            expires_at=1234567890,
        )
        from quantum_ai import siwc
        with (
            patch("quantum_ai.siwc._assert_secure_keyring"),
            patch("quantum_ai.siwc._client_id_path", return_value=Path("/private/reference")),
            patch("quantum_ai.siwc.keyring.get_password", return_value=None),
            patch("quantum_ai.siwc.keyring.set_password") as set_password,
            patch("quantum_ai.siwc._read_private_metadata", side_effect=SIWCError("pointer unreadable")),
            patch("quantum_ai.siwc._write_private_metadata", side_effect=OSError("directory fsync failed")),
            patch("quantum_ai.siwc.keyring.delete_password") as delete_password,
        ):
            with self.assertRaisesRegex(SIWCError, "commit state is uncertain"):
                _save_credentials(result, "urn:uuid:test")
        set_password.assert_called_once()
        delete_password.assert_not_called()

    def test_save_credentials_fails_closed_if_existing_vault_cannot_be_read(self):
        result = OAuthResult(
            client_id="oaiapp_inspect-error",
            subject="subject",
            email="founder@example.invalid",
            scopes=(REQUIRED_SCOPE,),
            access_token="access",
            refresh_token="refresh",
            id_token="id",
            expires_at=1234567890,
        )
        from quantum_ai import siwc
        with (
            patch("quantum_ai.siwc._assert_secure_keyring"),
            patch("quantum_ai.siwc.keyring.get_password", side_effect=RuntimeError("vault locked")),
            patch("quantum_ai.siwc.keyring.set_password") as set_password,
        ):
            with self.assertRaisesRegex(SIWCError, "inspect the existing"):
                _save_credentials(result, "urn:uuid:test")
        set_password.assert_not_called()

    def test_authorization_url_requests_explicit_plan_scope(self):
        url = build_authorization_url(
            "http://127.0.0.1:1455/auth/callback",
            "state-test",
            "nonce-test",
            "verifier-test",
            "urn:uuid:host-test",
        )
        params = parse_qs(urlparse(url).query)
        self.assertEqual(params["client_id"], ["dynamic_agent_client"])
        self.assertEqual(params["ext_agent_host_id"], ["urn:uuid:host-test"])
        self.assertEqual(params["redirect_uri"], ["http://127.0.0.1:1455/auth/callback"])
        self.assertIn(REQUIRED_SCOPE, params["scope"][0].split())
        self.assertEqual(params["code_challenge_method"], ["S256"])

    def test_issued_client_reauthorization_omits_agent_hint(self):
        url = build_authorization_url(
            "http://127.0.0.1:1455/auth/callback",
            "state-test",
            "nonce-test",
            "verifier-test",
            "urn:uuid:host-test",
            client_id="oaiapp_test-issued-id",
        )
        params = parse_qs(urlparse(url).query)
        self.assertEqual(params["client_id"], ["oaiapp_test-issued-id"])
        self.assertNotIn("agent_name_hint", params)

    def test_callback_accepts_expected_state_and_granted_scope(self):
        callback = parse_callback_query(
            "code=one-time-code&state=state-test&client_id=oaiapp_test&scope=openid+chatgpt.tokens.use.direct",
            "state-test",
        )
        self.assertEqual(callback["code"], "one-time-code")
        self.assertEqual(callback["client_id"], "oaiapp_test")
        self.assertIn(REQUIRED_SCOPE, callback["scope"].split())

    def test_callback_accepts_state_bound_oauth_error(self):
        callback = parse_callback_query(
            "error=access_denied&state=state-test",
            "state-test",
        )
        self.assertEqual(callback["error"], "access_denied")

    def test_callback_accepts_official_issuer_parameter(self):
        callback = parse_callback_query(
            "code=one-time-code&state=state-test&client_id=oaiapp_test&scope=openid&iss=https%3A%2F%2Fauth.openai.com",
            "state-test",
        )
        self.assertEqual(callback["iss"], "https://auth.openai.com")

    def test_callback_rejects_untrusted_issuer_parameter(self):
        with self.assertRaisesRegex(SIWCError, "issuer mismatch"):
            parse_callback_query(
                "code=one-time-code&state=state-test&iss=https%3A%2F%2Fevil.example",
                "state-test",
            )

    def test_callback_rejects_duplicate_state(self):
        with self.assertRaises(SIWCError):
            parse_callback_query("state=state-test&state=attacker&code=abc", "state-test")

    def test_callback_rejects_state_mismatch(self):
        with self.assertRaises(SIWCError):
            parse_callback_query("state=attacker&code=abc", "state-test")

    def test_callback_rejects_unexpected_parameters(self):
        with self.assertRaises(SIWCError):
            parse_callback_query("state=state-test&code=abc&access_token=secret", "state-test")

    def test_callback_rejects_malformed_query(self):
        with self.assertRaises(SIWCError):
            parse_callback_query("state=state-test&broken", "state-test")


if __name__ == "__main__":
    unittest.main()
