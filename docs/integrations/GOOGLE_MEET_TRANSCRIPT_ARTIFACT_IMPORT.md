# Google Meet post-meeting transcript artifact import

Status: IMPLEMENTED IN PR #103 / Foundation validation #747 PASSED (397 tests) / Vexa validation #311 PASSED on exact head `2090d1d7a7a7cfc10e46f5893cc496e723471246` / live Google acceptance pending.

This is a post-meeting, read-only Google Meet REST API workflow. It is not a bot join, live transcript, live media stream or real-time intervention.

## Preconditions

1. Google OAuth is connected in the Quantum-AI OS credential vault and the existing `meetings.space.readonly` grant is valid.
2. Google Calendar has been synchronized locally.
3. The exact primary Calendar event has an explicit founder attendance delegation in the local attendance queue.
4. The event remains confirmed and its Meet URL/start/end still match the delegation.
5. Required host/participant permission and consent for transcript access have been obtained.
6. Google has generated a transcript artifact. Not every meeting has one.

## Run

From the repository root on the founder's Mac:

```bash
cd "$HOME/Downloads/Quantum-AI"
source .venv/bin/activate

python3 scripts/import-google-meet-transcript-artifact.py \\
  --event-id "EXACT_GOOGLE_CALENDAR_EVENT_ID" \\
  --consent-confirmed
```

The importer resolves the conference record from the delegated meeting space and occurrence; it does not accept a conference ID from an email or transcript. It rejects missing/ambiguous records, changed Calendar occurrences, unauthorized access, expired credentials, missing transcripts, malformed timestamps and transcript entries outside the 30-day window.

The source artifact is written under:

`~/.local/share/quantum-ai/reports/meet-artifacts/`

The artifact directory is owner-only (0700) and the JSON file is owner-only (0600); existing artifacts are never overwritten. The JSON preserves Meet resource names, text, timestamps, participant resource references, language and import provenance. Participant resource references are not proof of who spoke and must not be mapped to speaker labels automatically.

By default, the command also builds a founder-review draft through the existing consent-gated evidence pipeline and exports both PDF and DOCX to the configured private reports directory (`QUANTUM_REPORTS_DIR` or `~/.local/share/quantum-ai/reports`). Install the optional writers first with `python -m pip install -e '.[reports]'`. Use `--report-format pdf`, `docx`, `both` (default), or `none` to control exports. Long transcript entries are split at the evidence pipeline's per-segment limit without dropping text.

## Current limitations

- The importer now bridges entries into the existing consent-gated evidence pipeline and can generate private DOCX/PDF founder-review drafts. Decisions, commitments, owners, risks and action items are not inferred.
- Foundation validation #747 passed 397 tests and Vexa authenticated Compose validation #311 passed on exact PR head `2090d1d7a7a7cfc10e46f5893cc496e723471246`. These are code/CI results only; live Google API permission and artifact availability on the founder account remain pending. Live Google API permission/artifact availability on the founder account remains pending.
- Google documents `conferenceRecords.list` as returning only meetings where the authenticated user is the meeting organizer; invitee-only meetings are not guaranteed to be discoverable.
- No email is sent, no Calendar event is changed, no meeting is joined and no report is shared.
- Live Vexa browser authentication remains blocked by Google's automated-browser rejection. Do not rerun the browser profile provisioner or use stealth/security workarounds.
