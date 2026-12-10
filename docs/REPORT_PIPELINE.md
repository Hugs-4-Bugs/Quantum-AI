# Evidence-to-report draft pipeline

Status: IMPLEMENTED / UNIT-TESTED IN PR; not connected to a live meeting adapter.

`quantum_ai.evidence_report.build_report_draft` converts the consent-gated in-memory
`MeetingEvidencePipeline` into a `MeetingReport` accepted by the existing Markdown,
DOCX and PDF renderers.

## Safety properties
- Requires active consent at report-build time.
- Uses only final segments already accepted by the evidence pipeline.
- Preserves segment timestamps, speaker labels, evidence references and supplied confidence.
- Does not infer decisions, commitments, owners, deadlines, sentiment or risks.
- Marks the result as a founder-review draft and documents attribution limitations.
- Refuses report generation after consent withdrawal.

## Explicit limitations
This is not speech recognition, diarization, semantic summarization, a live Vexa connector,
or automatic export. The caller must supply verified meeting metadata and explicitly invoke
the export command after founder review. Raw audio and transcript evidence remain in memory
until the process ends or consent withdrawal clears the pipeline.


## Audit integration
The foreground capture supervisor records delegation validation, consent activation, bot join/leave, blocked stop conditions and report creation in the local audit ledger. Audit persistence is fail-closed before remote join: if the ledger cannot be verified or appended, the bot is not started. Consent withdrawal purges transcript evidence even if remote leave or audit persistence reports an error. The ledger stores opaque identifiers and reason codes only.
