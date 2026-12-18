import tempfile
import unittest
from pathlib import Path

from quantum_ai.report import Evidence, EvidenceKind, correct_report_evidence
from quantum_ai.report_export import ReportExportError, _sections, default_report_output_path, export_report, load_report_json, report_from_dict


SAMPLE = {
    "meeting_title": "Client discovery",
    "platform": "google_meet",
    "started_at": "2026-12-10T10:00:00+05:30",
    "ended_at": "2026-12-10T10:30:00+05:30",
    "ai_disclosure": "Quantum-AI disclosed its identity.",
    "consent_status": "Granted by all required participants.",
    "participants": ["Client representative", "Quantum-AI"],
    "summary": ["Client needs a workflow assessment."],
    "decisions": [{"source_ref": "transcript:00:12", "statement": "Schedule a technical review.", "confidence": "medium"}],
    "action_items": [{"description": "Share requirements", "owner": "Client", "due_date": "2026-12-12", "status": "Open"}],
    "risks": ["Budget not confirmed."],
    "open_questions": ["Who approves procurement?"],
    "transcript_limitations": ["One speaker label was uncertain."],
}


class ReportExportTests(unittest.TestCase):
    def test_report_payload_is_validated(self):
        report = report_from_dict(SAMPLE)
        self.assertEqual(report.meeting_title, "Client discovery")
        self.assertEqual(len(report.decisions), 1)
        self.assertEqual(len(report.action_items), 1)

    def test_decisions_reject_non_decision_evidence_kinds(self):
        for kind in ("participant_assertion", "commitment", "fact", "request"):
            with self.subTest(kind=kind):
                invalid = {
                    **SAMPLE,
                    "decisions": [{
                        "source_ref": "transcript:1",
                        "statement": "A participant said this.",
                        "kind": kind,
                    }],
                }
                with self.assertRaisesRegex(ReportExportError, "kind 'decision'"):
                    report_from_dict(invalid)

    def test_verified_participant_provenance_is_in_shared_export_sections(self):
        from dataclasses import replace
        report = replace(
            report_from_dict(SAMPLE),
            participant_context=({
                "speaker_id": "spk-1",
                "display_label": "Founder",
                "participant_resource_id": "participants/founder",
                "attribution_basis": "founder_live_confirmation",
            },),
        )
        sections = dict(_sections(report))
        self.assertEqual(
            sections["Verified participant context"],
            ["Founder — participant resource: participants/founder; attribution basis: founder_live_confirmation"],
        )

    def test_default_output_uses_private_configured_reports_directory(self):
        import os
        with tempfile.TemporaryDirectory() as directory:
            configured = Path(directory) / "private-reports"
            previous = os.environ.get("QUANTUM_REPORTS_DIR")
            os.environ["QUANTUM_REPORTS_DIR"] = str(configured)
            try:
                output = default_report_output_path("Client discovery / Phase 1", "pdf")
            finally:
                if previous is None:
                    os.environ.pop("QUANTUM_REPORTS_DIR", None)
                else:
                    os.environ["QUANTUM_REPORTS_DIR"] = previous
            self.assertEqual(output.parent, configured)
            self.assertEqual(output.suffix, ".pdf")
            self.assertTrue(output.name.endswith("-client-discovery-phase-1.pdf"))
            self.assertEqual(configured.stat().st_mode & 0o777, 0o700)

    def test_default_output_accepts_explicit_private_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            configured = Path(directory) / "scheduled-reports"
            output = default_report_output_path("Scheduled client meeting", "docx", directory=configured)
            self.assertEqual(output.parent, configured)
            self.assertEqual(configured.stat().st_mode & 0o777, 0o700)

    def test_default_output_rejects_non_private_existing_directory(self):
        import os
        with tempfile.TemporaryDirectory() as directory:
            configured = Path(directory) / "shared-reports"
            configured.mkdir(mode=0o755)
            configured.chmod(0o755)
            previous = os.environ.get("QUANTUM_REPORTS_DIR")
            os.environ["QUANTUM_REPORTS_DIR"] = str(configured)
            try:
                with self.assertRaisesRegex(ReportExportError, "owner-only permissions"):
                    default_report_output_path("Client discovery", "docx")
            finally:
                if previous is None:
                    os.environ.pop("QUANTUM_REPORTS_DIR", None)
                else:
                    os.environ["QUANTUM_REPORTS_DIR"] = previous
    def test_platform_roster_is_rendered_as_metadata_not_speaker_attribution(self):
        from dataclasses import replace
        report = replace(
            report_from_dict(SAMPLE),
            platform_roster=({
                "participant_resource_name": "conferenceRecords/abc/participants/p1",
                "display_label": "Client",
                "identity_kind": "anonymous",
                "google_user_resource_id": None,
                "identity_verified": False,
            },),
        )
        sections = dict(_sections(report))
        self.assertEqual(
            sections["Google Meet participant roster (platform display labels; not speaker attribution)"],
            ["Client — kind: anonymous; signed-in Google user resource present: no"],
        )
        with self.assertRaises(ReportExportError):
            report_from_dict({**SAMPLE, "platform_roster": [{"display_label": "Forged"}]})

    def test_rejects_unknown_fields(self):
        with self.assertRaises(ReportExportError):
            report_from_dict({**SAMPLE, "send_email": True})

    def test_rejects_naive_timestamps(self):
        invalid = {**SAMPLE, "started_at": "2026-12-10T10:00:00"}
        with self.assertRaises(ReportExportError):
            report_from_dict(invalid)

    def test_rejects_end_before_start(self):
        invalid = {**SAMPLE, "ended_at": "2026-12-10T09:00:00+05:30"}
        with self.assertRaises(ReportExportError):
            report_from_dict(invalid)

    def test_pending_review_status_is_included_in_docx_and_pdf_sections(self):
        report = report_from_dict(SAMPLE)
        sections = dict(_sections(report))
        self.assertEqual(sections["Founder review status"], ["PENDING_FOUNDER_REVIEW"])

    def test_exports_docx_without_overwriting(self):
        report = report_from_dict(SAMPLE)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "meeting.docx"
            export_report(report, output, "docx")
            self.assertTrue(output.is_file())
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(ReportExportError):
                export_report(report, output, "docx")

    def test_exports_pdf_without_overwriting(self):
        report = report_from_dict(SAMPLE)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "meeting.pdf"
            export_report(report, output, "pdf")
            self.assertTrue(output.is_file())
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(ReportExportError):
                export_report(report, output, "pdf")

    def test_rejects_mismatched_extension(self):
        report = report_from_dict(SAMPLE)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ReportExportError):
                export_report(report, Path(directory) / "meeting.docx", "pdf")

    def test_loads_json_from_file(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "meeting.json"
            source.write_text(json.dumps(SAMPLE), encoding="utf-8")
            self.assertEqual(load_report_json(source).meeting_title, "Client discovery")

    def test_rejects_oversized_json_file(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "large.json"
            source.write_text(" " * 1_000_001, encoding="utf-8")
            with self.assertRaises(ReportExportError):
                load_report_json(source)


    def test_founder_correction_preserves_unrelated_decisions_and_questions(self):
        from dataclasses import replace
        original = replace(
            report_from_dict(SAMPLE),
            evidence_register=(
                Evidence(
                    "transcript:unverified-1", "We may discuss pricing next week.",
                    kind=EvidenceKind.PARTICIPANT_ASSERTION,
                ),
            ),
        )
        corrected = correct_report_evidence(
            original,
            source_ref="transcript:unverified-1",
            replacement="The client requested a pricing discussion next week.",
            kind=EvidenceKind.REQUEST,
            founder_note="Confirmed against the founder's meeting notes.",
        )
        self.assertEqual(corrected.decisions, original.decisions)
        self.assertEqual(corrected.open_questions, original.open_questions)
        self.assertEqual(original.evidence_register[0].kind, EvidenceKind.PARTICIPANT_ASSERTION)
        self.assertEqual(corrected.evidence_register[0].kind, EvidenceKind.REQUEST)

    def test_founder_correction_updates_only_the_matching_open_question(self):
        from dataclasses import replace
        original = replace(
            report_from_dict(SAMPLE),
            evidence_register=(
                Evidence(
                    "transcript:question-1", "Who owns procurement approval?",
                    kind=EvidenceKind.OPEN_QUESTION,
                ),
            ),
            open_questions=(
                "Who owns procurement approval?",
                "What is the target launch date?",
            ),
        )
        corrected = correct_report_evidence(
            original,
            source_ref="transcript:question-1",
            replacement="The client confirmed that the CFO owns procurement approval.",
            kind=EvidenceKind.FACT,
            founder_note="Confirmed by the founder after the meeting.",
        )
        self.assertEqual(corrected.open_questions, ("What is the target launch date?",))
        self.assertEqual(original.open_questions, (
            "Who owns procurement approval?",
            "What is the target launch date?",
        ))

    def test_founder_can_correct_classified_evidence_and_history_is_preserved(self):
        from quantum_ai.report_export import correct_report_json_dict
        payload = {
            **SAMPLE,
            "decisions": [],
            "evidence_register": [{
                "source_ref": "transcript:abc123",
                "statement": "We might review the proposal next week.",
                "confidence": "0.88",
                "kind": "participant_assertion",
                "speaker": "Client",
                "verified_by_founder": False,
            }],
            "review_status": "PENDING_FOUNDER_REVIEW",
            "review_history": [],
        }
        corrected = correct_report_json_dict(
            payload, source_ref="transcript:abc123",
            replacement="The client requested a proposal review next week.",
            kind="request", founder_note="Confirmed against meeting notes.",
        )
        self.assertEqual(payload["evidence_register"][0]["kind"], "participant_assertion")
        self.assertEqual(corrected["evidence_register"][0]["kind"], "request")
        self.assertTrue(corrected["evidence_register"][0]["verified_by_founder"])
        self.assertEqual(corrected["review_status"], "FOUNDER_REVIEWED")
        self.assertEqual(len(corrected["review_history"]), 1)
        self.assertEqual(corrected["decisions"], [])

    def test_founder_correction_requires_unique_existing_source_reference(self):
        from quantum_ai.report_export import correct_report_json_dict
        payload = {
            **SAMPLE, "decisions": [],
            "evidence_register": [{
                "source_ref": "transcript:one", "statement": "Unverified statement",
                "kind": "participant_assertion",
            }],
        }
        with self.assertRaisesRegex(ReportExportError, "exactly one"):
            correct_report_json_dict(
                payload, source_ref="transcript:missing", replacement="Corrected",
                kind="fact", founder_note="Verified.",
            )
        with self.assertRaises(ReportExportError):
            correct_report_json_dict(
                payload, source_ref="transcript:one", replacement="",
                kind="fact", founder_note="Verified.",
            )

    def test_evidence_register_rejects_duplicate_source_references(self):
        payload = {
            **SAMPLE, "decisions": [],
            "evidence_register": [
                {"source_ref": "same", "statement": "A", "kind": "fact"},
                {"source_ref": "same", "statement": "B", "kind": "request"},
            ],
        }
        with self.assertRaisesRegex(ReportExportError, "unique"):
            report_from_dict(payload)



    def test_evidence_classification_and_founder_review_history_render_in_docx_sections(self):
        from dataclasses import replace
        report = replace(
            report_from_dict(SAMPLE),
            evidence_register=(
                Evidence(
                    "transcript:ref-1", "Client requested a follow-up.",
                    "0.9", EvidenceKind.REQUEST, "Client", True,
                ),
            ),
            review_status="FOUNDER_REVIEWED",
            review_history=("transcript:ref-1: founder correction",),
        )
        sections = dict(_sections(report))
        self.assertEqual(sections["Founder review status"], ["FOUNDER_REVIEWED"])
        self.assertEqual(
            sections["Classified evidence register"],
            ["[request] Client requested a follow-up. (source: transcript:ref-1; speaker: Client; confidence: 0.9; founder-confirmed: yes)"],
        )
        self.assertEqual(sections["Founder correction history"], ["transcript:ref-1: founder correction"])



if __name__ == "__main__":
    unittest.main()
