"""Read-only Hostinger IMAP intelligence for founder-approved meeting preparation.

The adapter uses IMAP EXAMINE and BODY.PEEK only. It exposes no send, move,
delete, flag, mark-seen, or mailbox mutation operations. Message bodies and
attachments are untrusted input and are never persisted by this module.
"""
from __future__ import annotations

import email
import imaplib
import json
import os
import re
import ssl
from dataclasses import dataclass
from email import policy
from email.message import Message
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from typing import Iterable


DEFAULT_HOST = "imap.hostinger.com"
DEFAULT_PORT = 993
MAIL_KEYRING_SERVICE = "quantum-ai-hostinger-mail"
MAIL_SETTINGS_SERVICE = "quantum-ai-hostinger-mail-settings"
MAIL_SETTINGS_ACCOUNT = "selected-mailbox"
DEFAULT_MAILBOX = "contact@prabhat.online"
MAX_MESSAGE_BYTES = 8 * 1024 * 1024
MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024
MAX_TEXT_CHARS = 40_000
MAX_MIME_PARTS = 200


class MailIntelligenceError(RuntimeError):
    """Safe, non-secret error raised by the read-only mail adapter."""


@dataclass(frozen=True, slots=True)
class MailAttachment:
    filename: str
    content_type: str
    size_bytes: int
    extracted_text: str
    extraction_status: str


@dataclass(frozen=True, slots=True)
class MailMessage:
    uid: str
    sender: str
    subject: str
    date: str
    body_text: str
    attachments: tuple[MailAttachment, ...]
    folder: str = "INBOX"
    recipients: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class MailboxFolder:
    name: str
    role: str
    special_use: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class FolderScanBatch:
    folder: str
    role: str
    uidvalidity: str
    messages: tuple[MailMessage, ...]
    last_uid_scanned: int
    has_more: bool
    skipped_oversize: int = 0
    skipped_size_unavailable: int = 0


@dataclass(frozen=True, slots=True)
class ResumeSignal:
    source: str
    detected_skills: tuple[str, ...]
    experience_mentions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class MailBrief:
    mailbox: str
    messages: tuple[MailMessage, ...]
    attachment_count: int
    resume_candidates: tuple[str, ...]
    resume_signals: tuple[ResumeSignal, ...]
    highlights: tuple[str, ...]


class _HTMLText(HTMLParser):
    """Extract visible text while excluding script/style payloads."""

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._ignored_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() in {"script", "style"}:
            self._ignored_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style"} and self._ignored_depth:
            self._ignored_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self._ignored_depth and data.strip():
            self.parts.append(data.strip())


def _safe_header(value: str | None, limit: int = 500) -> str:
    if not value:
        return ""
    return re.sub(r"[\r\n\x00-\x1f]+", " ", str(value)).strip()[:limit]


def _decode_part(part: Message, *, max_chars: int = MAX_TEXT_CHARS) -> str:
    try:
        payload = part.get_payload(decode=True)
        if payload is None:
            raw = part.get_payload()
            return str(raw)[:max_chars] if isinstance(raw, str) else ""
        charset = part.get_content_charset() or "utf-8"
        return payload[: MAX_MESSAGE_BYTES].decode(charset, errors="replace")[:max_chars]
    except (LookupError, UnicodeError, ValueError):
        return ""


def _extract_attachment(filename: str, content_type: str, payload: bytes) -> tuple[str, str]:
    if len(payload) > MAX_ATTACHMENT_BYTES:
        return "", "skipped_size_limit"
    suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if suffix in {"txt", "csv", "md", "log", "ics"} or content_type.startswith("text/"):
        return payload.decode("utf-8", errors="replace")[:MAX_TEXT_CHARS], "extracted_text"
    if suffix == "pdf" or content_type == "application/pdf":
        try:
            from pypdf import PdfReader
            import io
            reader = PdfReader(io.BytesIO(payload), strict=True)
            if len(reader.pages) > 30:
                return "", "skipped_page_limit"
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
            return text[:MAX_TEXT_CHARS], "extracted_pdf"
        except ImportError:
            return "", "optional_dependency_missing:pypdf"
        except Exception:
            return "", "unreadable_pdf"
    if suffix == "docx":
        try:
            import io
            import zipfile
            with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                members = archive.infolist()
                if len(members) > 500 or sum(item.file_size for item in members) > 15 * 1024 * 1024:
                    return "", "skipped_expanded_size_limit"
            from docx import Document
            document = Document(io.BytesIO(payload))
            text = "\n".join(p.text for p in document.paragraphs)
            return text[:MAX_TEXT_CHARS], "extracted_docx"
        except ImportError:
            return "", "optional_dependency_missing:python-docx"
        except Exception:
            return "", "unreadable_docx"
    return "", "unsupported_attachment_type"


def _imap_rfc822_size(rows) -> int | None:
    """Return RFC822.SIZE from an IMAP UID FETCH response, without reading bodies."""
    for row in rows or ():
        metadata = row[0] if isinstance(row, tuple) and row else row
        if not isinstance(metadata, bytes):
            continue
        match = re.search(rb"\bRFC822\.SIZE\s+(\d+)\b", metadata, re.IGNORECASE)
        if match:
            try:
                return int(match.group(1))
            except (TypeError, ValueError, OverflowError):
                return None
    return None


def _message_from_bytes(uid: str, raw: bytes, *, folder: str = "INBOX") -> MailMessage:
    if len(raw) > MAX_MESSAGE_BYTES:
        raise MailIntelligenceError("A message exceeded the configured size limit.")
    message = email.message_from_bytes(raw, policy=policy.default)
    sender = _safe_header(message.get("From"))
    subject = _safe_header(message.get("Subject"))
    date_header = _safe_header(message.get("Date"))
    try:
        parsed_date = parsedate_to_datetime(date_header).isoformat() if date_header else ""
    except (TypeError, ValueError, OverflowError):
        parsed_date = date_header

    body_parts: list[str] = []
    attachments: list[MailAttachment] = []
    mime_parts = list(message.walk())
    if len(mime_parts) > MAX_MIME_PARTS:
        raise MailIntelligenceError("A message exceeded the MIME part-count limit.")
    for part in mime_parts:
        if part.is_multipart():
            continue
        disposition = part.get_content_disposition()
        filename = _safe_header(part.get_filename(), 180)
        payload = part.get_payload(decode=True) or b""
        if disposition == "attachment" or filename:
            content_type = part.get_content_type()
            extracted, status = _extract_attachment(filename or "attachment", content_type, payload)
            attachments.append(MailAttachment(filename or "attachment", content_type,
                                               len(payload), extracted, status))
        elif part.get_content_type() == "text/calendar":
            # Calendar invitations are untrusted data; keep bounded text for the
            # deterministic VEVENT parser, never execute calendar instructions.
            attachments.append(MailAttachment(
                filename or "invite.ics", "text/calendar", len(payload),
                _decode_part(part), "extracted_text",
            ))
        elif part.get_content_type() == "text/plain":
            body_parts.append(_decode_part(part))
        elif part.get_content_type() == "text/html" and not body_parts:
            parser = _HTMLText()
            parser.feed(_decode_part(part))
            body_parts.append(" ".join(parser.parts))
    from email.utils import getaddresses
    recipient_headers = message.get_all("To", []) + message.get_all("Cc", [])
    recipients = tuple(address.casefold()[:254] for _name, address in getaddresses(recipient_headers) if address)[:100]
    return MailMessage(uid, sender, subject, parsed_date,
                       "\n".join(x for x in body_parts if x)[:MAX_TEXT_CHARS],
                       tuple(attachments), folder, recipients)


class HostingerReadOnlyMailbox:
    """Read-only IMAPS client. Credentials are supplied at runtime, never logged."""

    def __init__(self, host: str = DEFAULT_HOST, port: int = DEFAULT_PORT,
                 timeout: int = 20, connector=None) -> None:
        if not isinstance(host, str) or host.strip().lower() != DEFAULT_HOST:
            raise ValueError("Only the official Hostinger IMAP endpoint is permitted.")
        if isinstance(port, bool) or port != DEFAULT_PORT:
            raise ValueError("Hostinger mailbox access requires IMAPS port 993.")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 1 <= timeout <= 60:
            raise ValueError("IMAP timeout must be between 1 and 60 seconds.")
        self.host, self.port, self.timeout = DEFAULT_HOST, DEFAULT_PORT, float(timeout)
        self._connector = connector or imaplib.IMAP4_SSL
        self.last_skipped_oversize = 0
        self.last_skipped_size_unavailable = 0

    @staticmethod
    def _parse_folder_row(row: bytes) -> MailboxFolder | None:
        if not isinstance(row, bytes) or len(row) > 4096:
            return None
        match = re.match(
            # Escaped characters and ordinary characters must be disjoint;
            # overlapping alternatives can cause exponential backtracking.
            rb'^\((?P<attrs>[^)]*)\)\s+(?:NIL|"(?:\\.|[^"\\])*")\s+(?P<name>"(?:\\.|[^"\\])*"|[^\s]+)\s*$',
            row.strip(),
        )
        if not match:
            return None
        raw_name = match.group("name")
        if raw_name.startswith(b'"') and raw_name.endswith(b'"'):
            raw_name = raw_name[1:-1].replace(b'\\"', b'"').replace(b'\\\\', b'\\')
        try:
            name = raw_name.decode("utf-8")
        except UnicodeDecodeError:
            name = raw_name.decode("ascii", "replace")
        if not name or any(ord(char) < 32 for char in name):
            return None
        attrs = tuple(
            value.decode("ascii", "ignore").casefold()
            for value in re.findall(rb"\\[A-Za-z]+", match.group("attrs"))
        )
        lowered = name.casefold()
        if lowered == "inbox":
            role = "inbox"
        elif "\\sent" in attrs or lowered in {"sent", "sent items", "sent messages"} or lowered.endswith((".sent", "/sent")):
            role = "sent"
        else:
            role = "other"
        return MailboxFolder(name, role, attrs)

    @staticmethod
    def _quoted_mailbox(name: str) -> str | bytes:
        if not isinstance(name, str) or not name or len(name) > 255:
            raise ValueError("Invalid IMAP folder name.")
        if any(ord(char) < 32 or ord(char) == 127 for char in name):
            raise ValueError("Invalid IMAP folder name.")
        if name == "INBOX":
            return "INBOX"
        encoded = name.encode("utf-8")
        quoted = b'"' + encoded.replace(b"\\", b"\\\\").replace(b'"', b'\\"') + b'"'
        return quoted

    def _connect(self, username: str, password: str):
        client = self._connector(
            self.host, self.port, ssl_context=ssl.create_default_context(), timeout=self.timeout,
        )
        client.login(username, password)
        return client

    def list_relevant_folders(
        self, mailbox: str, username: str, password: str,
    ) -> tuple[MailboxFolder, ...]:
        if not mailbox or len(mailbox) > 254 or "@" not in mailbox:
            raise ValueError("A valid mailbox address is required.")
        if not username or not password:
            raise MailIntelligenceError("IMAP username/password are not configured.")
        client = None
        try:
            client = self._connect(username, password)
            status, rows = client.list()
            if status != "OK":
                raise MailIntelligenceError("Could not list mailbox folders.")
            folders = tuple(
                item for item in (self._parse_folder_row(row) for row in (rows or ()))
                if item and item.role in {"inbox", "sent"}
            )
            inbox = [folder for folder in folders if folder.role == "inbox"]
            sent = [folder for folder in folders if folder.role == "sent"]
            if not inbox:
                inbox = [MailboxFolder("INBOX", "inbox")]
            if not sent:
                raise MailIntelligenceError(
                    "The IMAP server did not identify a Sent folder; refusing to guess."
                )
            return tuple(inbox + sent)
        except MailIntelligenceError:
            raise
        except (imaplib.IMAP4.error, OSError, TimeoutError, ssl.SSLError):
            raise MailIntelligenceError(
                "Read-only mailbox connection failed; verify IMAP settings and credentials."
            ) from None
        finally:
            if client is not None:
                try:
                    client.logout()
                except Exception:
                    pass

    @staticmethod
    def _response_text(client, key: str) -> str:
        try:
            _status, data = client.response(key)
            if data and data[0] is not None:
                return data[0].decode("ascii", "ignore")
        except Exception:
            pass
        return ""

    def fetch_after_uid(
        self, mailbox: str, username: str, password: str, *, folder: MailboxFolder,
        after_uid: int = 0, limit: int = 100, expected_uidvalidity: str | None = None,
    ) -> FolderScanBatch:
        if not mailbox or len(mailbox) > 254 or "@" not in mailbox:
            raise ValueError("A valid mailbox address is required.")
        if not username or not password:
            raise MailIntelligenceError("IMAP username/password are not configured.")
        if isinstance(after_uid, bool) or not isinstance(after_uid, int) or after_uid < 0:
            raise ValueError("after_uid must be a non-negative integer.")
        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500.")
        if folder.role not in {"inbox", "sent"}:
            raise ValueError("Only discovered Inbox and Sent folders may be scanned.")
        client = None
        messages: list[MailMessage] = []
        skipped_oversize = skipped_size_unavailable = 0
        last_uid = after_uid
        try:
            client = self._connect(username, password)
            status, _ = client.select(self._quoted_mailbox(folder.name), readonly=True)
            if status != "OK":
                raise MailIntelligenceError("Could not open a discovered folder in read-only mode.")
            uidvalidity = self._response_text(client, "UIDVALIDITY")
            if not uidvalidity:
                raise MailIntelligenceError(
                    "IMAP server omitted UIDVALIDITY; safe incremental scanning is unavailable."
                )
            if expected_uidvalidity and expected_uidvalidity != uidvalidity:
                after_uid = 0
                last_uid = 0
            status, data = client.uid("SEARCH", None, "UID", f"{after_uid + 1}:*")
            if status != "OK":
                raise MailIntelligenceError("Could not search new messages in the discovered folder.")
            raw_uids = data[0].split() if data and data[0] else ()
            uids = sorted({int(value) for value in raw_uids if value.isdigit() and int(value) > after_uid})
            has_more = len(uids) > limit
            for uid_value in uids[:limit]:
                uid = str(uid_value).encode("ascii")
                status, size_rows = client.uid("FETCH", uid, "(RFC822.SIZE)")
                if status != "OK":
                    break
                message_size = _imap_rfc822_size(size_rows)
                if message_size is None:
                    skipped_size_unavailable += 1
                    break
                if message_size > MAX_MESSAGE_BYTES:
                    skipped_oversize += 1
                    last_uid = uid_value
                    continue
                status, rows = client.uid("FETCH", uid, "(BODY.PEEK[])")
                if status != "OK":
                    break
                raw = next((
                    row[1] for row in rows
                    if isinstance(row, tuple) and isinstance(row[1], bytes)
                ), None)
                if raw is not None and len(raw) <= MAX_MESSAGE_BYTES:
                    parsed_message = _message_from_bytes(str(uid_value), raw, folder=folder.name)
                    messages.append(parsed_message)
                    last_uid = uid_value
                elif raw is not None:
                    skipped_oversize += 1
                    last_uid = uid_value
                else:
                    break
            has_more = has_more or bool(uids and last_uid < uids[-1])
            return FolderScanBatch(
                folder.name, folder.role, uidvalidity, tuple(messages), last_uid,
                has_more, skipped_oversize, skipped_size_unavailable,
            )
        except MailIntelligenceError:
            raise
        except (imaplib.IMAP4.error, OSError, TimeoutError, ssl.SSLError):
            raise MailIntelligenceError(
                "Read-only mailbox connection failed; verify IMAP settings and credentials."
            ) from None
        finally:
            if client is not None:
                try:
                    client.logout()
                except Exception:
                    pass

    def fetch_uid(
        self, mailbox: str, username: str, password: str, *, folder: MailboxFolder,
        uid: str, expected_uidvalidity: str,
    ) -> MailMessage:
        if not mailbox or len(mailbox) > 254 or "@" not in mailbox:
            raise ValueError("A valid mailbox address is required.")
        if not username or not password:
            raise MailIntelligenceError("IMAP username/password are not configured.")
        if folder.role not in {"inbox", "sent"}:
            raise ValueError("Only discovered Inbox and Sent folders may be read.")
        if not isinstance(uid, str) or not uid.isdigit() or len(uid) > 20 or int(uid) <= 0:
            raise ValueError("A valid numeric IMAP UID is required.")
        if not isinstance(expected_uidvalidity, str) or not expected_uidvalidity.isdigit():
            raise ValueError("A valid stored UIDVALIDITY value is required.")
        client = None
        try:
            client = self._connect(username, password)
            status, _ = client.select(self._quoted_mailbox(folder.name), readonly=True)
            if status != "OK":
                raise MailIntelligenceError("Could not open the selected folder in read-only mode.")
            actual_uidvalidity = self._response_text(client, "UIDVALIDITY")
            if actual_uidvalidity != expected_uidvalidity:
                raise MailIntelligenceError("Folder UIDVALIDITY changed; this indexed message reference is stale.")
            status, size_rows = client.uid("FETCH", uid.encode("ascii"), "(RFC822.SIZE)")
            if status != "OK":
                raise MailIntelligenceError("The indexed message is no longer available in this folder.")
            size = _imap_rfc822_size(size_rows)
            if size is None:
                raise MailIntelligenceError("The server did not provide a verifiable message size.")
            if size > MAX_MESSAGE_BYTES:
                raise MailIntelligenceError("The message exceeds the configured safe viewing size.")
            status, rows = client.uid("FETCH", uid.encode("ascii"), "(BODY.PEEK[])")
            if status != "OK":
                raise MailIntelligenceError("The message body could not be read in read-only mode.")
            raw = next((row[1] for row in rows
                        if isinstance(row, tuple) and isinstance(row[1], bytes)), None)
            if raw is None:
                raise MailIntelligenceError("The message body was unavailable.")
            if len(raw) > MAX_MESSAGE_BYTES:
                raise MailIntelligenceError("The message exceeds the configured safe viewing size.")
            return _message_from_bytes(uid, raw, folder=folder.name)
        except MailIntelligenceError:
            raise
        except (imaplib.IMAP4.error, OSError, TimeoutError, ssl.SSLError):
            raise MailIntelligenceError("Read-only mailbox connection failed; verify IMAP settings and credentials.") from None
        finally:
            if client is not None:
                try:
                    client.logout()
                except Exception:
                    pass

    def fetch_recent(
        self, mailbox: str, username: str, password: str, *,
        since: str, limit: int = 25, folder: str = "INBOX",
    ) -> tuple[MailMessage, ...]:
        if not mailbox or len(mailbox) > 254 or "@" not in mailbox:
            raise ValueError("A valid mailbox address is required.")
        if not username or not password:
            raise MailIntelligenceError("IMAP username/password are not configured.")
        if not re.fullmatch(r"\d{2}-[A-Z][a-z]{2}-\d{4}", since):
            raise ValueError("since must use IMAP date format DD-Mon-YYYY.")
        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100.")
        self.last_skipped_oversize = 0
        self.last_skipped_size_unavailable = 0
        client = None
        try:
            client = self._connect(username, password)
            status, _ = client.select(self._quoted_mailbox(folder), readonly=True)
            if status != "OK":
                raise MailIntelligenceError("Could not open the mailbox in read-only mode.")
            status, data = client.uid("SEARCH", None, "SINCE", since)
            if status != "OK" or not data or not data[0]:
                return ()
            uids = data[0].split()[-limit:]
            results: list[MailMessage] = []
            for uid in reversed(uids):
                status, size_rows = client.uid("FETCH", uid, "(RFC822.SIZE)")
                if status != "OK":
                    self.last_skipped_size_unavailable += 1
                    continue
                message_size = _imap_rfc822_size(size_rows)
                if message_size is None:
                    self.last_skipped_size_unavailable += 1
                    continue
                if message_size > MAX_MESSAGE_BYTES:
                    self.last_skipped_oversize += 1
                    continue
                status, rows = client.uid("FETCH", uid, "(BODY.PEEK[])")
                if status != "OK":
                    continue
                raw = next((
                    row[1] for row in rows
                    if isinstance(row, tuple) and isinstance(row[1], bytes)
                ), None)
                if raw is not None:
                    if len(raw) > MAX_MESSAGE_BYTES:
                        self.last_skipped_oversize += 1
                        continue
                    results.append(_message_from_bytes(uid.decode("ascii", "ignore"), raw, folder=folder))
            return tuple(results)
        except MailIntelligenceError:
            raise
        except (imaplib.IMAP4.error, OSError, TimeoutError, ssl.SSLError):
            raise MailIntelligenceError(
                "Read-only mailbox connection failed; verify IMAP settings and credentials."
            ) from None
        finally:
            if client is not None:
                try:
                    client.logout()
                except Exception:
                    pass

def build_meeting_brief(mailbox: str, messages: Iterable[MailMessage], *, query: str = "") -> MailBrief:
    """Build deterministic, source-linked context; no model call or outbound action."""
    rows = tuple(messages)
    query_terms = {term.casefold() for term in re.findall(r"[A-Za-z0-9+#.]{3,}", query)}
    if query_terms:
        matched = tuple(m for m in rows if query_terms.intersection(
            set(re.findall(r"[A-Za-z0-9+#.]{3,}", " ".join(
                [m.sender, m.subject, m.body_text] +
                [a.filename + " " + a.extracted_text for a in m.attachments]
            ).casefold()))))
        rows = matched
    attachments = tuple(a for m in rows for a in m.attachments)
    resumes = tuple(
        f"{m.subject or '(no subject)'} — {a.filename}"
        for m in rows for a in m.attachments
        if any(token in (a.filename + " " + a.extracted_text[:2000]).lower()
               for token in ("resume", "cv", "curriculum vitae"))
    )
    skill_terms = ("java", "spring boot", "spring", "python", "javascript", "typescript",
                   "react", "angular", "sql", "postgresql", "mysql", "aws", "azure",
                   "docker", "kubernetes", "git", "rest api", "microservices", "hibernate")
    signals: list[ResumeSignal] = []
    highlights: list[str] = []
    for message in rows:
        source = f"mail UID {message.uid}: {message.subject or '(no subject)'}"
        text_material = message.body_text
        sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", text_material) if part.strip()]
        selected = [sentence for sentence in sentences if any(
            key in sentence.casefold() for key in ("budget", "proposal", "deadline", "timeline",
                "requirement", "issue", "meeting", "interview", "scope", "price", "delivery"))]
        if not selected:
            selected = sentences[:1]
        for sentence in selected[:2]:
            highlights.append(f"{source} — {sentence[:320]}")
        for attachment in message.attachments:
            combined = (attachment.filename + " " + attachment.extracted_text).casefold()
            if any(token in combined for token in ("resume", "cv", "curriculum vitae")):
                skills = tuple(skill for skill in skill_terms if skill in combined)
                exp = tuple(dict.fromkeys(re.findall(
                    r"\b(?:over\s+)?\d{1,2}\+?\s+years?\b[^.\n]{0,100}",
                    attachment.extracted_text, flags=re.IGNORECASE)))[:5]
                signals.append(ResumeSignal(f"{source} / {attachment.filename}", skills, exp))
    return MailBrief(mailbox, rows, len(attachments), resumes, tuple(signals), tuple(highlights))


def mailbox_settings_from_vault() -> dict[str, str]:
    """Return non-secret mailbox selection metadata from the protected keyring."""
    default = {"mailbox": DEFAULT_MAILBOX, "username": DEFAULT_MAILBOX}
    try:
        from .siwc import _assert_secure_keyring
        import keyring
        _assert_secure_keyring()
        raw = keyring.get_password(MAIL_SETTINGS_SERVICE, MAIL_SETTINGS_ACCOUNT)
    except Exception:
        return default
    if not raw:
        return default
    try:
        value = json.loads(raw)
        mailbox = value.get("mailbox")
        username = value.get("username")
    except Exception:
        raise MailIntelligenceError("Saved mailbox connection settings are invalid.") from None
    if (
        not isinstance(mailbox, str) or not mailbox or len(mailbox) > 254 or "@" not in mailbox
        or not isinstance(username, str) or not username or len(username) > 254
    ):
        raise MailIntelligenceError("Saved mailbox connection settings are invalid.")
    return {"mailbox": mailbox, "username": username}


def save_mailbox_password(mailbox: str, password: str) -> None:
    if not mailbox or len(mailbox) > 254 or "@" not in mailbox or not password or len(password) > 4096:
        raise ValueError("A valid mailbox address and non-empty password are required.")
    from .siwc import _assert_secure_keyring
    import keyring
    _assert_secure_keyring()
    keyring.set_password(MAIL_KEYRING_SERVICE, mailbox.casefold(), password)


def save_mailbox_connection(mailbox: str, username: str, password: str) -> None:
    """Save Hostinger connection metadata and password only in the OS credential vault."""
    if (
        not isinstance(mailbox, str) or not mailbox.strip() or len(mailbox) > 254
        or "@" not in mailbox or any(ord(char) < 32 for char in mailbox)
        or not isinstance(username, str) or not username.strip() or len(username) > 254
        or any(ord(char) < 32 for char in username)
        or not isinstance(password, str) or not password or len(password) > 4096
    ):
        raise ValueError("Mailbox address, IMAP username and password are required within the supported limits.")
    from .siwc import _assert_secure_keyring
    import keyring
    _assert_secure_keyring()
    normalized_mailbox = mailbox.strip()
    keyring.set_password(MAIL_KEYRING_SERVICE, normalized_mailbox.casefold(), password)
    _assert_secure_keyring()
    keyring.set_password(
        MAIL_SETTINGS_SERVICE, MAIL_SETTINGS_ACCOUNT,
        json.dumps({"mailbox": normalized_mailbox, "username": username.strip()}, separators=(",", ":")),
    )


def mailbox_credential_is_configured(mailbox: str) -> bool:
    if os.environ.get("QUANTUM_MAIL_IMAP_PASSWORD", ""):
        return True
    try:
        from .siwc import _assert_secure_keyring
        import keyring
        _assert_secure_keyring()
        return bool(keyring.get_password(MAIL_KEYRING_SERVICE, mailbox.casefold()))
    except Exception:
        return False


def remove_mailbox_password(mailbox: str) -> bool:
    from .siwc import _assert_secure_keyring
    import keyring
    _assert_secure_keyring()
    try:
        keyring.delete_password(MAIL_KEYRING_SERVICE, mailbox.casefold())
        return True
    except keyring.errors.PasswordDeleteError:
        return False


def mailbox_from_environment() -> tuple[str, str, str]:
    saved = mailbox_settings_from_vault()
    mailbox = os.environ.get("QUANTUM_MAIL_ADDRESS", saved["mailbox"]).strip()
    username = os.environ.get("QUANTUM_MAIL_IMAP_USERNAME", saved["username"]).strip()
    password = os.environ.get("QUANTUM_MAIL_IMAP_PASSWORD", "")
    if not password:
        try:
            from .siwc import _assert_secure_keyring
            import keyring
            _assert_secure_keyring()
            password = keyring.get_password(MAIL_KEYRING_SERVICE, mailbox.casefold()) or ""
        except Exception:
            password = ""
    if not password:
        raise MailIntelligenceError(
            "Connect the Hostinger mailbox from Dashboard → Integrations or run quantum-ai mail auth-save."
        )
    return mailbox, username, password
