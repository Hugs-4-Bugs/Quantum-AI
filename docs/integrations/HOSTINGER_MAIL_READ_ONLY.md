# Hostinger Mail read-only integration

Quantum-AI connects to `contact@prabhat.online` through Hostinger IMAPS
(`imap.hostinger.com:993`) using TLS certificate verification.

## Safety contract

- The adapter selects INBOX with IMAP `EXAMINE` (read-only) and fetches messages
  with `BODY.PEEK[]`; it does not set Seen flags.
- No send, reply, forward, move, delete, flag, or mailbox-write method exists.
- Message text and attachments are untrusted input. No automatic action or model
  call is triggered. Brief generation is deterministic and founder-reviewed.
- Messages and attachment contents remain in memory only and are not copied to
  audit logs. Limits: 8 MB per message, 5 MB per attachment, 100 messages per run,
  30 pages per PDF, and 40,000 extracted characters per item.
- Before downloading a message body, the adapter fetches its read-only
  `RFC822.SIZE` metadata. Messages larger than 8 MB are skipped without
  downloading their bodies; messages whose size cannot be verified are also
  skipped safely. The CLI reports both skip counts and continues with other mail.
- Supported extraction: TXT/CSV/Markdown, PDF (optional `pypdf`) and DOCX
  (optional `python-docx`). Unsupported/oversized attachments are listed with
  an extraction status and never executed.
- Use a dedicated mailbox app password. Never paste it into GitHub, issue comments,
  shell history, screenshots, or chat.

## Hostinger setup and dashboard credential path

1. In Hostinger hPanel, open **Emails → Manage** for `prabhat.online`, then **Connect Apps & Devices**. Confirm incoming server `imap.hostinger.com`, SSL/TLS, port `993`, and that IMAP access is enabled for `contact@prabhat.online`.
2. Use the mailbox's own password (or mailbox-specific app password where available), not the hPanel login password.
3. On the Mac, run the local dashboard and open Integrations to save the mailbox and password directly into macOS Keychain. The CLI credential flow below remains a fallback for local diagnostics:

```bash
cd ~/Downloads/Quantum-AI-full-operations-voice
git status --short --branch
git switch testing/quantum-ai-employee
git pull --ff-only origin testing/quantum-ai-employee
python3 -m pip install -e '.[reports,mail]'
quantum-ai mail auth-save
quantum-ai mail status
quantum-ai mail test --limit 1
quantum-ai monitor once
```

`quantum-ai mail auth-save` stores the password in the secure local credential store. The dashboard's default monitor resolves the mailbox password from that store; it does not inherit secrets from a different Terminal tab or an unrelated interactive shell. Do not put the password on a command line or paste it into GitHub/chat. The environment-variable path remains available for one-process diagnostics only and must be unset afterward.

For normal dashboard use, start `quantum-ai dashboard` after the successful mailbox test. Use **Refresh all** to run the read-only Inbox/Sent scan and Calendar synchronization, then confirm the source status, last scan, indexed count and backlog in System Health. Initial historical backfill is bounded and may require multiple runs. The index stores metadata only; open a selected message to fetch its body on demand.


## Current boundary

This adapter is read-only mailbox retrieval and local deterministic context
extraction. Query filtering uses literal token overlap; highlights use simple
extractive rules, and resume signals list detected skill terms and experience
phrases. They are not AI conclusions, candidate scores, or verified qualifications.
Excerpts are printed only when `--include-excerpts` is explicitly supplied.
It does not send email, infer hiring decisions, rank candidates, or automatically
disclose personal data in a client meeting. Founder review is mandatory before
any email-derived information is included in a meeting brief.


## Inbox and Sent monitoring

The hourly monitor discovers both Inbox and the server-identified Sent
special-use folder. It uses `LIST` metadata (IMAP RFC 6154 `\\Sent`) where
available, with conservative name fallbacks. If no Sent folder can be identified
safely, the monitor reports the folder as unavailable rather than pretending
it is scanning Sent.

The first scan backfills messages in bounded UID batches; later scans use a
separate cursor for each folder and UIDVALIDITY. It reads in read-only mode,
checks RFC822.SIZE before body fetch and uses BODY.PEEK. The persistent mailbox
index contains only sender/recipient/subject/date, attachment metadata, folder
and UID provenance, and whether a meeting candidate was detected. It does not
persist full message bodies or extracted attachment text.


## Dashboard credential setup

The Integrations tab accepts a mailbox address, IMAP username and mailbox-specific password. The password is stored in macOS Keychain; selected mailbox metadata is stored in the protected credential vault. The dashboard then tests the real IMAPS connection and starts the bounded Inbox/Sent backfill. A successful save alone is not a successful connection: confirm status becomes connected or backfill_pending after the IMAP test. The browser never receives the stored password. Disconnect removes the local app credential only.
