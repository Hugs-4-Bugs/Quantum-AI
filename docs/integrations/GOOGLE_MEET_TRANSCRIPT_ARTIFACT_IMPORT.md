# Google Meet post-meeting transcript artifact import

Status: IMPLEMENTED IN PR #103 / CI AND LIVE GOOGLE ACCEPTANCE PENDING.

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

The output is written under:

`~/.local/share/quantum-ai/reports/meet-artifacts/`

The directory is owner-only (0700) and the JSON file is owner-only (0600). The JSON preserves Meet resource names, text, timestamps, participant resource references, language and import provenance. Participant resource references are not proof of who spoke and must not be mapped to speaker labels automatically.

## Current limitations

- JSON artifact import only. The next step is to adapt these entries into the existing transcript evidence pipeline and generate the private DOCX/PDF founder report.
- GitHub CI and live Google API permission/availability on the founder account remain pending.
- This does not verify that a transcript exists for any specific meeting.
- No email is sent, no Calendar event is changed, no meeting is joined and no report is shared.
- Live Vexa browser authentication remains blocked by Google's automated-browser rejection. Do not rerun the browser profile provisioner or use stealth/security workarounds.
