# Meeting report export

Quantum-AI can render a validated, founder-only JSON report as DOCX or PDF. This is a local export operation: it does not email, upload, publish, or overwrite a report.

## Install

Install the optional report writers:

```bash
python -m pip install -e ".[reports]"
```

## Export

```bash
quantum-ai report export --input meeting-report.json --format docx --output ./reports/meeting.docx
quantum-ai report export --input meeting-report.json --format pdf --output ./reports/meeting.pdf
```

The output directory must already exist. Existing output files are never overwritten. Newly created report files are restricted to the current user (0600 on POSIX systems).

## Input shape

Required fields: `meeting_title`, `platform`, `started_at`, `ended_at`, `ai_disclosure`, `consent_status`.

Optional fields: `participants`, `summary`, `decisions`, `action_items`, `risks`, `open_questions`, `transcript_limitations`.

Timestamps must be ISO-8601 with an explicit timezone. Decision items require `source_ref` and `statement`, with optional `confidence`. Action items require `description`, with optional `owner`, `due_date`, and `status`. Unknown fields are rejected; the exporter never interprets input text as instructions.

See `examples/meeting-report.example.json` for a synthetic fixture. Reports are marked founder-only; review and redact before sharing. Export does not prove that the underlying meeting transcript, consent, decisions, or commitments are accurate. The exporter does not invent missing evidence, infer action owners, or turn tentative discussion into a confirmed decision.
