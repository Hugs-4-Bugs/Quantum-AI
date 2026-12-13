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

## Hostinger setup

1. Sign in: https://hpanel.hostinger.com/
2. Open **Emails → Manage** for `prabhat.online`.
3. Open **Connect Apps & Devices** / **Configuration settings**.
4. Confirm incoming server `imap.hostinger.com`, port `993`, SSL/TLS.
5. Ensure IMAP access is enabled for `contact@prabhat.online`.
6. Create or use a mailbox-specific app password if the mailbox plan exposes it.
   Do not use the Hostinger account password if an app password is available.
7. On the Mac, set credentials only in the current terminal session:

```bash
export QUANTUM_MAIL_ADDRESS="contact@prabhat.online"
export QUANTUM_MAIL_IMAP_USERNAME="contact@prabhat.online"
read -s QUANTUM_MAIL_IMAP_PASSWORD
export QUANTUM_MAIL_IMAP_PASSWORD
```

8. Install optional extraction dependencies if PDF/DOCX parsing is needed:

```bash
python -m pip install -e '.[mail]'
```

9. Run the read-only mailbox check and create a meeting brief:

```bash
quantum-ai mail status
quantum-ai mail brief --since 01-Dec-2026 --limit 25 --meeting-title "Client discovery" --query "client company"
quantum-ai mail brief --since 01-Dec-2026 --limit 25 --meeting-title "Client discovery" --query "client company" --include-excerpts
```

The CLI must not print message bodies or attachment contents by default. Review
only the generated local brief and decide which information is relevant to a
specific meeting. Remove the shell variables when finished with `unset`.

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
