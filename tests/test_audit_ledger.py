import json
import os
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from quantum_ai.audit import AuditEventType, new_audit_event
from quantum_ai.audit_ledger import AppendOnlyAuditLedger, AuditLedgerError, GENESIS


class AppendOnlyAuditLedgerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "audit.jsonl"
        self.ledger = AppendOnlyAuditLedger(self.path)

    def event(self, reason):
        return new_audit_event(AuditEventType.CONSENT_GRANTED, "delegation-opaque",
                               "meeting-opaque", "founder", reason)

    def test_audit_event_accepts_opaque_resource_identifiers(self):
        event = new_audit_event(
            AuditEventType.CONSENT_GRANTED,
            "delegation-opaque",
            "conferenceRecords/abc/participants/p1",
            "founder",
            "consent_granted",
        )
        self.assertEqual(event.meeting_id, "conferenceRecords/abc/participants/p1")

    def test_audit_event_rejects_free_form_pii_and_secret_like_metadata(self):
        invalid = (
            {"delegation_id": "founder@example.com"},
            {"meeting_id": "https://meet.google.com/abc-defg-hij"},
            {"actor_ref": "Prabhat Kumar"},
            {"reason_code": "client name Prabhat"},
            {"reason_code": "token=secret"},
            {"reason_code": "consent granted"},
        )
        for override in invalid:
            args = {
                "delegation_id": "delegation-opaque",
                "meeting_id": "meeting-opaque",
                "actor_ref": "founder",
                "reason_code": "consent_granted",
            }
            args.update(override)
            with self.subTest(override=override), self.assertRaises(ValueError):
                new_audit_event(AuditEventType.CONSENT_GRANTED, **args)

    def test_audit_event_rejects_unregistered_event_type(self):
        with self.assertRaises(ValueError):
            new_audit_event("consent.granted", "delegation-opaque", "meeting-opaque", "founder", "consent_granted")

    def test_append_once_durably_rejects_duplicate_event_key(self):
        first = self.ledger.append_once(self.event("same_receipt_ref"))
        second = self.ledger.append_once(self.event("same_receipt_ref"))
        self.assertTrue(first)
        self.assertFalse(second)
        self.assertEqual(self.ledger.verify()[0], 1)

    def test_concurrent_append_once_has_exactly_one_winner(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        barrier = Barrier(12)

        def attempt(_index):
            barrier.wait()
            return self.ledger.append_once(self.event("one_native_receipt"))

        with ThreadPoolExecutor(max_workers=12) as executor:
            results = list(executor.map(attempt, range(12)))
        self.assertEqual(results.count(True), 1)
        self.assertEqual(results.count(False), 11)
        self.assertEqual(self.ledger.verify()[0], 1)

    def test_appends_hash_chained_records(self):
        first = self.ledger.append(self.event("consent_granted"))
        second = self.ledger.append(self.event("bot_join_authorized"))
        self.assertNotEqual(first, second)
        self.assertEqual(self.ledger.verify(), (2, second))
        records = [json.loads(line) for line in self.path.read_text().splitlines()]
        self.assertEqual(records[0]["previous_hash"], GENESIS)
        self.assertEqual(records[1]["previous_hash"], first)

    def test_read_recent_verifies_chain_and_returns_bounded_minimal_rows(self):
        self.ledger.append(self.event("consent_granted"))
        self.ledger.append(self.event("report_created"))
        count, digest, events = self.ledger.read_recent(limit=1)
        self.assertEqual(count, 2)
        self.assertEqual(digest, self.ledger.verify()[1])
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["reason_code"], "report_created")
        self.assertEqual(set(events[0]), {"event_type", "occurred_at", "reason_code"})

    def test_read_recent_detects_corrupt_chain(self):
        self.ledger.append(self.event("consent_granted"))
        self.path.write_text(self.path.read_text().replace("consent_granted", "tampered"))
        with self.assertRaises(AuditLedgerError):
            self.ledger.read_recent(limit=5)

    def test_read_recent_validates_limit_and_handles_missing_file(self):
        self.assertEqual(self.ledger.read_recent(limit=5), (0, GENESIS, ()))
        for invalid in (0, 501, True, 1.5):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    self.ledger.read_recent(limit=invalid)

    def test_tampering_is_detected(self):
        self.ledger.append(self.event("consent_granted"))
        self.path.write_text(self.path.read_text().replace("consent_granted", "consent_denied"))
        with self.assertRaises(AuditLedgerError):
            self.ledger.verify()

    def test_corrupt_existing_ledger_blocks_future_append(self):
        self.path.write_text("{not-json}\n")
        with self.assertRaises(AuditLedgerError):
            self.ledger.append(self.event("new_event"))

    def test_partial_os_writes_are_completed(self):
        import quantum_ai.audit_ledger as ledger_module
        real_write = os.write
        calls = []
        def short_write(fd, payload):
            calls.append(len(payload))
            return real_write(fd, payload[:7])
        with mock.patch.object(ledger_module.os, "write", side_effect=short_write):
            digest = self.ledger.append(self.event("consent_granted"))
        self.assertGreater(len(calls), 1)
        self.assertEqual(self.ledger.verify(), (1, digest))

    def test_unexpected_record_fields_are_rejected(self):
        self.ledger.append(self.event("consent_granted"))
        envelope = json.loads(self.path.read_text().splitlines()[0])
        envelope["unexpected"] = "value"
        self.path.write_text(json.dumps(envelope) + "\\n")
        with self.assertRaises(AuditLedgerError):
            self.ledger.verify()

    def test_symlinked_ledger_is_rejected_for_append_verify_and_read(self):
        target = self.path.parent / "target.jsonl"
        target.write_text("", encoding="utf-8")
        target.chmod(0o600)
        self.path.symlink_to(target)
        with self.assertRaises(AuditLedgerError):
            self.ledger.append(self.event("report_created"))
        with self.assertRaises(AuditLedgerError):
            self.ledger.verify()
        with self.assertRaises(AuditLedgerError):
            self.ledger.read_recent(limit=5)
        self.assertEqual(target.read_text(encoding="utf-8"), "")

    def test_group_or_world_readable_existing_ledger_is_rejected(self):
        self.path.write_text("", encoding="utf-8")
        self.path.chmod(0o640)
        with self.assertRaises(AuditLedgerError):
            self.ledger.append(self.event("report_created"))
        with self.assertRaises(AuditLedgerError):
            self.ledger.verify()
        with self.assertRaises(AuditLedgerError):
            self.ledger.read_recent(limit=5)

    def test_group_or_world_accessible_parent_directory_is_rejected(self):
        self.path.parent.chmod(0o755)
        with self.assertRaises(AuditLedgerError):
            self.ledger.append(self.event("report_created"))
        self.assertFalse(self.path.exists())
        with self.assertRaises(AuditLedgerError):
            self.ledger.verify()
        with self.assertRaises(AuditLedgerError):
            self.ledger.read_recent(limit=5)

    def test_symlinked_parent_directory_is_rejected(self):
        real_parent = self.path.parent / "real-ledger-dir"
        real_parent.mkdir(mode=0o700)
        real_parent.chmod(0o700)
        linked_parent = self.path.parent / "linked-ledger-dir"
        linked_parent.symlink_to(real_parent, target_is_directory=True)
        linked_ledger = AppendOnlyAuditLedger(linked_parent / "audit.jsonl")
        with self.assertRaises(AuditLedgerError):
            linked_ledger.append(self.event("report_created"))
        self.assertFalse((real_parent / "audit.jsonl").exists())

    def test_file_permissions_are_private(self):
        self.ledger.append(self.event("consent_granted"))
        self.assertEqual(os.stat(self.path).st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
