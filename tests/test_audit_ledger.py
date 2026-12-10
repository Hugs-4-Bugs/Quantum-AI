import json
import os
import tempfile
import unittest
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

    def test_appends_hash_chained_records(self):
        first = self.ledger.append(self.event("consent_granted"))
        second = self.ledger.append(self.event("bot_join_authorized"))
        self.assertNotEqual(first, second)
        self.assertEqual(self.ledger.verify(), (2, second))
        records = [json.loads(line) for line in self.path.read_text().splitlines()]
        self.assertEqual(records[0]["previous_hash"], GENESIS)
        self.assertEqual(records[1]["previous_hash"], first)

    def test_tampering_is_detected(self):
        self.ledger.append(self.event("consent_granted"))
        self.path.write_text(self.path.read_text().replace("consent_granted", "consent_denied"))
        with self.assertRaises(AuditLedgerError):
            self.ledger.verify()

    def test_corrupt_existing_ledger_blocks_future_append(self):
        self.path.write_text("{not-json}\n")
        with self.assertRaises(AuditLedgerError):
            self.ledger.append(self.event("new_event"))

    def test_file_permissions_are_private(self):
        self.ledger.append(self.event("consent_granted"))
        self.assertEqual(os.stat(self.path).st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
