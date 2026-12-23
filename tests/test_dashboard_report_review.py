from __future__ import annotations

import http.client
import json
import os
import stat
import tempfile
import threading
import time
import unittest
from datetime import datetime, timezone
from dataclasses import replace
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from quantum_ai.dashboard import (
    LocalDashboardServer,
    list_report_metadata,
    load_private_report_json,
    resolve_private_json_report,
)
from quantum_ai.dashboard_auth import (
    AUTHORIZATION_HEADER,
    DashboardRequestVerifier,
    canonical_request_bytes,
    encode_authorization_envelope,
)
from quantum_ai.audit import AuditEventType
from quantum_ai.report import Evidence, EvidenceKind, MeetingReport
from quantum_ai.report_export import (
    ReportExportError,
    report_from_dict,
    report_to_dict,
    save_report_json,
)


class ReportReviewContractTests(unittest.TestCase):
    def make_report(self) -> MeetingReport:
        start = datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc)
        end = datetime(2026, 12, 21, 10, 30, tzinfo=timezone.utc)
        evidence = Evidence(
            source_ref="transcript:meeting-segment-001",
            statement="The client requested a written estimate.",
            confidence="0.92",
            kind=EvidenceKind.PARTICIPANT_ASSERTION,
            speaker="Unverified speaker",
            verified_by_founder=False,
        )
        return MeetingReport(
            meeting_title="Client discovery",
            platform="google_meet",
            started_at=start,
            ended_at=end,
            ai_disclosure="AI capture disclosure provided.",
            consent_status="Participant consent was recorded.",
            participants=("Unverified speaker",),
            summary=("[2026-12-21T10:05:00+00:00] Unverified speaker: The client requested a written estimate.",),
            evidence_register=(evidence,),
            transcript_limitations=("Participant statements are assertions, not independently verified facts.",),
        )

    def test_structured_report_round_trip_preserves_evidence_and_provenance(self):
        report = self.make_report()
        payload = report_to_dict(report)
        restored = report_from_dict(payload)
        self.assertEqual(restored.meeting_title, report.meeting_title)
        self.assertEqual(restored.evidence_register, report.evidence_register)
        self.assertEqual(tuple(restored.summary), tuple(report.summary))
        self.assertEqual(restored.review_status, "PENDING_FOUNDER_REVIEW")

    def test_legacy_decisions_are_added_to_review_register_and_cannot_be_pre_marked_reviewed(self):
        report = replace(
            self.make_report(),
            evidence_register=(),
            decisions=(Evidence(
                source_ref="transcript:decision-001",
                statement="The parties agreed to consider a follow-up.",
                confidence="0.80",
                kind=EvidenceKind.DECISION,
                speaker="Unverified speaker",
                verified_by_founder=False,
            ),),
            review_status="FOUNDER_REVIEWED",
        )
        payload = report_to_dict(report)
        self.assertEqual(len(payload["evidence_register"]), 1)
        self.assertEqual(
            payload["evidence_register"][0]["source_ref"],
            "transcript:decision-001",
        )
        self.assertFalse(payload["evidence_register"][0]["verified_by_founder"])
        self.assertEqual(payload["review_status"], "PENDING_FOUNDER_REVIEW")

    def test_duplicate_evidence_source_references_are_rejected(self):
        report = self.make_report()
        duplicate = replace(
            report,
            evidence_register=tuple(report.evidence_register) + tuple(report.evidence_register),
        )
        with self.assertRaises(ReportExportError):
            report_to_dict(duplicate)

    def test_private_json_source_is_owner_only_indexed_and_never_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "reports"
            root.mkdir(mode=0o700)
            root.chmod(0o700)
            path = root / "source-report.json"
            payload = report_to_dict(self.make_report())
            saved = save_report_json(payload, path)
            original = saved.read_bytes()
            self.assertEqual(stat.S_IMODE(saved.stat().st_mode), 0o600)
            with self.assertRaises(ReportExportError):
                save_report_json(payload, path)
            self.assertEqual(saved.read_bytes(), original)
            self.assertEqual(resolve_private_json_report(root, saved.name), saved.resolve(strict=True))
            metadata = list_report_metadata(root)
            self.assertEqual(len(metadata), 1)
            self.assertTrue(metadata[0]["reviewable"])
            self.assertEqual(metadata[0]["meeting_title"], "Client discovery")
            self.assertEqual(metadata[0]["evidence_count"], 1)
            self.assertNotIn("statement", metadata[0])

    def test_private_json_resolver_rejects_symlinks_traversal_and_permissive_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "reports"
            root.mkdir(mode=0o700)
            root.chmod(0o700)
            outside = Path(tmp) / "outside.json"
            outside.write_text(json.dumps(report_to_dict(self.make_report())), encoding="utf-8")
            outside.chmod(0o600)
            link = root / "linked.json"
            link.symlink_to(outside)
            self.assertIsNone(resolve_private_json_report(root, link.name))
            self.assertIsNone(resolve_private_json_report(root, "../outside.json"))
            shared = root / "shared.json"
            shared.write_text(json.dumps(report_to_dict(self.make_report())), encoding="utf-8")
            shared.chmod(0o644)
            self.assertIsNone(resolve_private_json_report(root, shared.name))
            self.assertIsNone(load_private_report_json(root, shared.name))

    def test_report_review_audit_fails_closed_on_corrupt_or_symlinked_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reports = root / "reports"
            reports.mkdir(mode=0o700)
            reports.chmod(0o700)
            corrupt = root / "corrupt-audit.jsonl"
            corrupt.write_text("{malformed\\n", encoding="utf-8")
            corrupt.chmod(0o600)
            server = LocalDashboardServer(
                reports_dir=reports, audit_path=corrupt,
                mailbox="founder@example.com", port=0,
            )
            self.assertFalse(server._append_report_audit_event(
                AuditEventType.REPORT_CORRECTED, "opaque-source.json", "founder_report_evidence_corrected",
            ))

            target = root / "target.jsonl"
            target.write_text("", encoding="utf-8")
            target.chmod(0o600)
            linked = root / "linked-audit.jsonl"
            linked.symlink_to(target)
            symlink_server = LocalDashboardServer(
                reports_dir=reports, audit_path=linked,
                mailbox="founder@example.com", port=0,
            )
            self.assertFalse(symlink_server._append_report_audit_event(
                AuditEventType.REPORT_EXPORTED, "opaque-source.json", "founder_reviewed_report_exported",
            ))
            self.assertEqual(target.read_text(encoding="utf-8"), "")

    def test_native_protected_report_review_correction_and_export_work_end_to_end(self):
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        verifier = DashboardRequestVerifier(public_key)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reports = root / "reports"
            reports.mkdir(mode=0o700)
            reports.chmod(0o700)
            source_name = "client-discovery.json"
            source_path = reports / source_name
            source_payload = report_to_dict(self.make_report())
            save_report_json(source_payload, source_path)
            original_bytes = source_path.read_bytes()

            audit_path = root / "audit.jsonl"
            server = LocalDashboardServer(
                calendar_db_path=root / "calendar.sqlite3",
                reports_dir=reports,
                audit_path=audit_path,
                mailbox="founder@example.com",
                authorization_verifier=verifier,
                port=0,
            )
            server._sync_sources = lambda _scope: {}
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                deadline = time.monotonic() + 5
                while getattr(server, "_http_server", None) is None and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertIsNotNone(getattr(server, "_http_server", None))
                port = server.port

                def request(method: str, target: str, payload: dict | None = None, *, authorized: bool = True):
                    body = b"" if payload is None else json.dumps(
                        payload, ensure_ascii=False, separators=(",", ":"),
                    ).encode("utf-8")
                    headers = {
                        "Host": f"127.0.0.1:{port}",
                        "Origin": f"http://127.0.0.1:{port}",
                        "Content-Type": "application/json",
                        "Content-Length": str(len(body)),
                    }
                    if authorized:
                        issued_at = int(time.time())
                        nonce = os.urandom(16)
                        signature = private_key.sign(
                            canonical_request_bytes(method, target, body, issued_at, nonce)
                        )
                        headers[AUTHORIZATION_HEADER] = encode_authorization_envelope(
                            issued_at=issued_at, nonce=nonce, signature=signature,
                        )
                    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                    connection.request(method, target, body=body, headers=headers)
                    response = connection.getresponse()
                    raw = response.read()
                    status = response.status
                    connection.close()
                    try:
                        value = json.loads(raw.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        value = {}
                    return status, value

                detail_target = "/api/reports/detail?name=" + source_name
                denied_status, _ = request("GET", detail_target, authorized=False)
                self.assertEqual(denied_status, 403)

                pending_status, _ = request("POST", "/api/reports/export", {
                    "name": source_name, "format": "docx",
                })
                self.assertEqual(pending_status, 409)

                detail_status, detail = request("GET", detail_target)
                self.assertEqual(detail_status, 200)
                self.assertEqual(detail["report"]["review_status"], "PENDING_FOUNDER_REVIEW")

                correction_status, correction = request("POST", "/api/reports/correct", {
                    "source_name": source_name,
                    "source_ref": "transcript:meeting-segment-001",
                    "replacement": "The client requested a written estimate.",
                    "kind": "fact",
                    "founder_note": "Confirmed against the founder's contemporaneous meeting notes.",
                })
                self.assertEqual(correction_status, 201, correction)
                corrected_name = correction["name"]
                self.assertNotEqual(corrected_name, source_name)
                self.assertEqual(source_path.read_bytes(), original_bytes)

                corrected_path = reports / corrected_name
                self.assertTrue(corrected_path.is_file())
                self.assertEqual(stat.S_IMODE(corrected_path.stat().st_mode), 0o600)
                corrected_payload = json.loads(corrected_path.read_text(encoding="utf-8"))
                self.assertEqual(corrected_payload["review_status"], "FOUNDER_REVIEWED")
                self.assertTrue(corrected_payload["evidence_register"][0]["verified_by_founder"])
                self.assertEqual(corrected_payload["evidence_register"][0]["kind"], "fact")
                self.assertTrue(corrected_payload["review_history"])

                export_status, export_result = request("POST", "/api/reports/export", {
                    "name": corrected_name, "format": "docx",
                })
                self.assertEqual(export_status, 201, export_result)
                exported = reports / export_result["name"]
                self.assertTrue(exported.is_file())
                self.assertEqual(stat.S_IMODE(exported.stat().st_mode), 0o600)
                self.assertEqual(exported.suffix, ".docx")

                from quantum_ai.audit_ledger import AppendOnlyAuditLedger
                audit_count, _last_hash, recent = AppendOnlyAuditLedger(audit_path).read_recent(limit=10)
                self.assertEqual(audit_count, 2)
                self.assertEqual(
                    {item["event_type"] for item in recent},
                    {"report.corrected", "report.exported"},
                )
                self.assertEqual(stat.S_IMODE(audit_path.stat().st_mode), 0o600)
                raw_audit = audit_path.read_text(encoding="utf-8")
                self.assertNotIn("client-discovery", raw_audit)
                self.assertNotIn("written estimate", raw_audit)
                self.assertNotIn("founder@example.com", raw_audit)
            finally:
                http_server = getattr(server, "_http_server", None)
                if http_server is not None:
                    http_server.shutdown()
                thread.join(timeout=5)
                self.assertFalse(thread.is_alive())


if __name__ == "__main__":
    unittest.main()
