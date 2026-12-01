"""Read Max one-time codes from a mailbox the user owns."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email import message_from_bytes
from email.header import decode_header, make_header
from email.message import Message
import imaplib
import ipaddress
import ssl

from .const import (
    CONF_IMAP_HOST,
    CONF_IMAP_PASSWORD,
    CONF_IMAP_PORT,
    CONF_IMAP_USERNAME,
    DEFAULT_IMAP_FOLDER,
)

KIND_AUTH = "auth"
KIND_CONNECT = "connect"
KIND_DISABLED = "disabled"
KIND_TLS = "tls"


class MailError(Exception):
    """Mailbox login or fetch failed."""

    def __init__(self, message: str, *, kind: str = KIND_AUTH) -> None:
        super().__init__(message)
        self.kind = kind


def is_gmail_host(host: str) -> bool:
    value = (host or "").strip().lower()
    return value == "imap.gmail.com" or value.endswith(".gmail.com")


def is_local_mail_host(host: str) -> bool:
    """A mailbox on the same machine or LAN, not a public provider."""
    value = (host or "").strip().lower().rstrip(".")
    if not value or value in {"localhost", "127.0.0.1", "::1"}:
        return True
    if "." not in value or value.endswith((".local", ".lan", ".home", ".internal")):
        return True
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    return bool(address.is_private or address.is_loopback or address.is_link_local)


def normalize_imap_password(password: str, *, host: str = "") -> str:
    """Drop spaces. Gmail app passwords are 16 characters, sometimes shown with hyphens."""
    compact = "".join((password or "").split())
    if is_gmail_host(host):
        letters = compact.replace("-", "")
        if len(letters) == 16 and letters.isalnum():
            return letters
    return compact


def mailbox_settings(
    data: dict[str, object] | None,
    *,
    default_host: str = "",
    default_port: int | None = None,
) -> dict[str, object] | None:
    """Read IMAP settings from a Gemma payload. Missing username or password means no change."""
    if not isinstance(data, dict):
        return None
    username = str(data.get(CONF_IMAP_USERNAME) or "").strip()
    password = str(data.get(CONF_IMAP_PASSWORD) or "")
    if not username or not password.strip():
        return None
    host = str(data.get(CONF_IMAP_HOST) or default_host or "").strip()
    if not host:
        return None
    raw_port = data.get(CONF_IMAP_PORT)
    if raw_port in (None, ""):
        port = int(default_port) if default_port else (143 if is_local_mail_host(host) else 993)
    else:
        try:
            port = int(raw_port)
        except (TypeError, ValueError):
            return None
    if port < 1 or port > 65535:
        return None
    return {
        "host": host,
        "port": port,
        "username": username,
        "password": normalize_imap_password(password, host=host),
    }


def wants_implicit_ssl(port: int) -> bool:
    """993 is IMAPS. 143 is plaintext, with STARTTLS when the server offers it."""
    return int(port) != 143


def classify_imap_error(err: BaseException) -> MailError:
    blob = str(err).lower()
    if isinstance(err, ssl.SSLError) or any(
        hint in blob for hint in ("certificate", "ssl", "tls")
    ):
        return MailError("Mailbox TLS failed", kind=KIND_TLS)
    if any(
        hint in blob
        for hint in (
            "timed out",
            "timeout",
            "unreachable",
            "name or service not known",
            "nodename nor servname",
            "connection refused",
            "network is unreachable",
            "temporary failure in name resolution",
        )
    ):
        return MailError("Could not reach the mailbox server", kind=KIND_CONNECT)
    if any(
        hint in blob
        for hint in (
            "imap access is disabled",
            "web login required",
            "please log in via your web browser",
        )
    ):
        return MailError("IMAP is disabled for this mailbox", kind=KIND_DISABLED)
    return MailError("Mailbox login failed", kind=KIND_AUTH)


@dataclass(slots=True)
class MailMessage:
    """One IMAP message, already decoded."""

    uid: str
    sender: str
    subject: str
    body: str


def probe_imap(
    host: str,
    port: int,
    username: str,
    password: str,
    folder: str = DEFAULT_IMAP_FOLDER,
) -> None:
    """Login and open the folder so options can fail fast."""
    client = _connect(host, port, username, password)
    try:
        typ, _ = client.select(folder, readonly=True)
        if typ != "OK":
            raise MailError(f"Could not open folder {folder}")
    finally:
        _logout(client)


def fetch_recent_messages(
    host: str,
    port: int,
    username: str,
    password: str,
    folder: str = DEFAULT_IMAP_FOLDER,
    limit: int = 25,
) -> list[MailMessage]:
    """Newest-first messages from Max senders, plus unseen mail to filter locally."""
    client = _connect(host, port, username, password)
    try:
        typ, _ = client.select(folder, readonly=True)
        if typ != "OK":
            raise MailError(f"Could not open folder {folder}")
        uids = _collect_uids(client)
        messages: list[MailMessage] = []
        for uid in uids[:limit]:
            raw = _fetch_message(client, uid)
            if raw is None:
                continue
            parsed = message_from_bytes(raw)
            messages.append(
                MailMessage(
                    uid=uid,
                    sender=_header(parsed, "From"),
                    subject=_header(parsed, "Subject"),
                    body=_body(parsed),
                )
            )
        return messages
    except MailError:
        raise
    except imaplib.IMAP4.error as err:
        raise MailError("Mailbox search failed") from err
    finally:
        _logout(client)


def _ssl_context(*, verify: bool) -> ssl.SSLContext:
    context = ssl.create_default_context()
    if not verify:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    return context


def _open_client(host: str, port: int, *, verify: bool) -> imaplib.IMAP4:
    try:
        if wants_implicit_ssl(port):
            return imaplib.IMAP4_SSL(
                host, int(port), timeout=30, ssl_context=_ssl_context(verify=verify)
            )
        client = imaplib.IMAP4(host, int(port), timeout=30)
        _maybe_starttls(client, verify=verify)
        return client
    except MailError:
        raise
    except (OSError, imaplib.IMAP4.error) as err:
        raise classify_imap_error(err) from err


def _maybe_starttls(client: imaplib.IMAP4, *, verify: bool) -> None:
    try:
        typ, data = client.capability()
    except (imaplib.IMAP4.error, AttributeError):
        return
    blob = b" ".join(part for part in data if isinstance(part, bytes))
    if typ != "OK" or b"STARTTLS" not in blob.upper():
        return
    try:
        client.starttls(ssl_context=_ssl_context(verify=verify))
    except (imaplib.IMAP4.error, OSError, ssl.SSLError) as err:
        raise classify_imap_error(err) from err


def _connect(host: str, port: int, username: str, password: str) -> imaplib.IMAP4:
    host = (host or "").strip()
    username = (username or "").strip()
    password = normalize_imap_password(password, host=host)
    if not host or not username or not password:
        raise MailError("Mailbox host, username, and password are required")
    if is_gmail_host(host) and "@" not in username:
        raise MailError("Use the full mailbox email address", kind=KIND_AUTH)
    local = is_local_mail_host(host)
    try:
        client = _open_client(host, int(port), verify=True)
    except MailError as err:
        if err.kind != KIND_TLS or not local:
            raise
        client = _open_client(host, int(port), verify=False)
    try:
        _login(client, username, password)
        return client
    except MailError:
        _logout(client)
        raise


def _login(client: imaplib.IMAP4, username: str, password: str) -> None:
    try:
        client.login(username, password)
        return
    except imaplib.IMAP4.error as err:
        first = err
    try:
        client.authenticate(
            "PLAIN",
            lambda _challenge: f"\0{username}\0{password}".encode(),
        )
    except Exception as err:  # noqa: BLE001 - fall back must not crash the options form
        raise classify_imap_error(first or err) from err


def _logout(client: imaplib.IMAP4) -> None:
    try:
        client.logout()
    except (imaplib.IMAP4.error, OSError):
        try:
            client.shutdown()
        except (imaplib.IMAP4.error, OSError):
            pass


def _collect_uids(client: imaplib.IMAP4) -> list[str]:
    since = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%d-%b-%Y")
    found: list[str] = []
    seen: set[str] = set()
    queries = (
        ("UNSEEN",),
        ("FROM", "max.com", "SINCE", since),
        ("FROM", "hbomax.com", "SINCE", since),
        ("FROM", "hbo.com", "SINCE", since),
        ("FROM", "email.max.com", "SINCE", since),
        ("SUBJECT", "Max", "SINCE", since),
    )
    for criteria in queries:
        for uid in _search_uids(client, *criteria):
            if uid not in seen:
                seen.add(uid)
                found.append(uid)
    found.sort(key=_uid_sort, reverse=True)
    return found


def _uid_sort(uid: str) -> int:
    try:
        return int(uid)
    except ValueError:
        return 0


def _search_uids(client: imaplib.IMAP4, *criteria: str) -> list[str]:
    try:
        typ, data = client.uid("SEARCH", None, *criteria)
    except imaplib.IMAP4.error:
        return []
    if typ != "OK" or not data or not data[0]:
        return []
    tokens = data[0].split()
    uids: list[str] = []
    for token in tokens:
        uid = token.decode() if isinstance(token, bytes) else str(token)
        if uid:
            uids.append(uid)
    return uids


def _fetch_message(client: imaplib.IMAP4, uid: str) -> bytes | None:
    try:
        typ, data = client.uid("FETCH", uid, "(BODY.PEEK[])")
    except imaplib.IMAP4.error:
        return None
    if typ != "OK":
        return None
    return _message_bytes(data)


def _message_bytes(data: object) -> bytes | None:
    if isinstance(data, bytes):
        if b"\n" in data or data.lower().startswith(b"from:"):
            return data
        return None
    if isinstance(data, tuple):
        for part in data:
            found = _message_bytes(part)
            if found:
                return found
        return None
    if isinstance(data, list):
        for part in data:
            found = _message_bytes(part)
            if found:
                return found
    return None


def _header(message: Message, name: str) -> str:
    raw = message.get(name, "")
    if not raw:
        return ""
    try:
        return str(make_header(decode_header(raw)))
    except (LookupError, UnicodeError, TypeError, ValueError):
        return str(raw)


def _body(message: Message) -> str:
    texts: list[str] = []
    htmls: list[str] = []
    if message.is_multipart():
        for part in message.walk():
            ctype = part.get_content_type()
            if ctype == "text/plain":
                texts.append(_decode_part(part))
            elif ctype == "text/html":
                htmls.append(_decode_part(part))
        return "\n".join(part for part in texts if part) or "\n".join(
            part for part in htmls if part
        )
    if message.get_content_type() == "text/html":
        return _decode_part(message)
    return _decode_part(message)


def _decode_part(part: Message) -> str:
    payload = part.get_payload(decode=True)
    if payload is None:
        value = part.get_payload()
        return value if isinstance(value, str) else ""
    charset = part.get_content_charset() or "utf-8"
    try:
        return payload.decode(charset, errors="replace")
    except LookupError:
        return payload.decode("utf-8", errors="replace")
