"""Sent-copy cleaning: give the sender a copy of their own email with no tracking in it.

Why: the sender opening their own Sent mail (on any device) must never count as the recipient
opening it. The server cannot tell the two apart, so the sender's copy simply has nothing to load.

The original is deleted permanently rather than trashed: Gmail shows a "1 deleted message in
this conversation" bar for trashed messages, and its "View message" link would load the pixel.
Because the delete cannot be undone, the order of operations is the safety property (PRD 4.2):
  1. read the original from Sent               (read only)
  2. build the clean copy in memory            (no side effects)
  3. save the clean copy to the mailbox        (adds a message)
  4. download the saved copy and confirm it is in Sent and matches what was built, part by part
  5. only then delete the original
Any failure before step 5 leaves the original exactly as it was.
"""

import email
import hashlib
import html
import logging
import re
import time
import uuid
from collections.abc import Callable
from email import policy
from email.message import EmailMessage

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.security import decrypt_address, derive_token
from app.models import ConnectedAccount, Message, RecipientBinding, TrackedLink
from app.services.gmail import (
    GmailClient,
    GmailError,
    GmailNotConnected,
    GmailNotFound,
    client_for_account,
)

logger = logging.getLogger(__name__)

SEARCH_LIMIT = 10
COMPARED_HEADERS = ("From", "To", "Cc", "Subject", "Date", "Message-ID", "In-Reply-To")
ClientFactory = Callable[[ConnectedAccount], GmailClient]


class CleaningError(Exception):
    pass


def _parse(raw: bytes) -> EmailMessage:
    return email.message_from_bytes(raw, policy=policy.default)


def _text_parts(message: EmailMessage):
    for part in message.walk():
        if part.is_multipart() or part.get_content_disposition() == "attachment":
            continue
        if part.get_content_type() in ("text/html", "text/plain"):
            yield part


def contains_token(raw: bytes, token: str) -> bool:
    return any(token in part.get_content() for part in _text_parts(_parse(raw)))


def content_fingerprint(raw: bytes) -> list[tuple[str, str]]:
    """What a message says, independent of how it is encoded on the wire.

    Key headers plus the decoded bytes of every part (bodies and attachments). Two messages with
    the same fingerprint show the same content to the reader.
    """
    message = _parse(raw)
    items = [(name, " ".join(str(message.get(name, "")).split())) for name in COMPARED_HEADERS]
    for part in message.walk():
        if part.is_multipart():
            continue
        payload = part.get_payload(decode=True) or b""
        if part.get_content_maintype() == "text":
            payload = payload.replace(b"\r\n", b"\n").strip()
        items.append((part.get_content_type(), hashlib.sha256(payload).hexdigest()))
    return items


def build_clean_copy(raw: bytes, pixel_token: str, links: dict[str, str]) -> bytes:
    """Return the message with the pixel removed and tracked links restored.

    `links` maps each tracked URL to its original destination. Everything else (headers, date,
    recipients, attachments) is carried over. Raises CleaningError if the result would still
    contain any tracking, so a half-cleaned copy is never saved.
    """
    message = _parse(raw)
    pixel_tag = re.compile(rf"<img\b[^>]*{re.escape(pixel_token)}[^>]*>", re.IGNORECASE)

    for part in _text_parts(message):
        original = part.get_content()
        is_html = part.get_content_type() == "text/html"
        cleaned = pixel_tag.sub("", original) if is_html else original
        for tracked_url, destination in links.items():
            replacement = html.escape(destination, quote=True) if is_html else destination
            cleaned = cleaned.replace(tracked_url, replacement)
        if cleaned != original:
            charset = part.get_content_charset() or "utf-8"
            subtype = part.get_content_subtype()
            part.set_content(cleaned, subtype=subtype, charset=charset, cte="quoted-printable")

    result = message.as_bytes(policy=policy.default.clone(linesep="\r\n"))
    leftovers = [pixel_token, *(url.rsplit("/", 1)[1] for url in links)]
    if any(contains_token(result, token) for token in leftovers):
        raise CleaningError("tracking is still present after cleaning")
    return result


def _find_original(gmail: GmailClient, recipient: str, pixel_token: str):
    """Locate the sent message by its unique pixel token. Returns (id, raw, labels, thread)."""
    for candidate in gmail.search(f"in:sent to:{recipient} newer_than:2d", SEARCH_LIMIT):
        raw, labels, thread_id = gmail.get_raw(candidate)
        if "SENT" in labels and "TRASH" not in labels and contains_token(raw, pixel_token):
            return candidate, raw, labels, thread_id
    return None


def _set(db: Session, message: Message, status: str, detail: str | None = None) -> str:
    message.sent_copy_status = status
    message.sent_copy_detail = detail[:500] if detail else None
    db.commit()
    return status


def _discard_bad_copy(gmail: GmailClient, clean_id: str) -> None:
    """A saved copy that failed verification must not linger as a duplicate in Sent."""
    try:
        gmail.trash(clean_id)
    except GmailError:
        logger.warning("could not remove unverified clean copy %s", clean_id)


def clean_sent_copy(
    db: Session, message_id: uuid.UUID, client_factory: ClientFactory = client_for_account
) -> str:
    """Run one cleaning attempt and return the resulting `sent_copy_status`.

    `not_found` means the message is not in Sent yet (Undo Send window); the caller may retry.
    """
    message = db.scalar(select(Message).where(Message.id == message_id).with_for_update())
    if message is None:
        return "skipped"
    if message.sent_copy_status in ("cleaned", "skipped"):
        return message.sent_copy_status
    if message.status != "sent":
        return _set(db, message, "skipped", f"message is {message.status}")

    account = db.get(ConnectedAccount, message.account_id)
    binding = db.scalar(select(RecipientBinding).where(RecipientBinding.message_id == message.id))
    try:
        gmail = client_factory(account)
    except GmailNotConnected as exc:
        return _set(db, message, "skipped", str(exc))

    base = get_settings().public_base_url
    pixel_token = derive_token(message.id, "pixel")
    tracked = db.scalars(select(TrackedLink).where(TrackedLink.message_id == message.id)).all()
    links = {
        f"{base}/r/{derive_token(message.id, f'link:{link.position}')}": link.validated_destination
        for link in tracked
    }
    resuming = message.sent_copy_status == "inserted" and message.clean_copy_provider_id

    try:
        # Steps 1-2: read the original and build what the clean copy must contain.
        if resuming:
            # A previous attempt saved the clean copy but stopped before deleting the original.
            original_id, clean_id = message.provider_message_id, message.clean_copy_provider_id
            try:
                raw, labels, thread_id = gmail.get_raw(original_id)
            except GmailNotFound:
                # Gmail reported an error on the earlier delete but carried it out anyway.
                saved_labels, _ = gmail.get_labels(clean_id)
                if "SENT" in saved_labels and "TRASH" not in saved_labels:
                    return _set(db, message, "cleaned")
                return _set(db, message, "failed", "original is gone and no clean copy is in Sent")
        else:
            recipient = decrypt_address(binding.recipient_address_encrypted)
            found = _find_original(gmail, recipient, pixel_token)
            if found is None:
                return _set(db, message, "not_found", "not in Sent yet")
            original_id, raw, labels, thread_id = found
        expected = build_clean_copy(raw, pixel_token, links)

        # Step 3: save the clean copy, and record it before anything else so that a crash
        # here can never lead to a second copy being inserted on retry.
        if not resuming:
            keep = [label for label in labels if label not in ("TRASH", "DRAFT", "UNREAD")]
            clean_id = gmail.insert(expected, thread_id, keep)
            message.provider_message_id = original_id
            message.provider_thread_id = thread_id
            message.clean_copy_provider_id = clean_id
            _set(db, message, "inserted")

        # Step 4: download what Gmail actually stored and compare it with what was built.
        saved_raw, saved_labels, saved_thread = gmail.get_raw(clean_id)
        problem = None
        if "SENT" not in saved_labels or "TRASH" in saved_labels:
            problem = "clean copy was not confirmed in Sent"
        elif saved_thread != thread_id:
            problem = "clean copy landed in a different conversation"
        elif content_fingerprint(saved_raw) != content_fingerprint(expected):
            problem = "clean copy does not match the original's content"
        if problem:
            _discard_bad_copy(gmail, clean_id)
            message.clean_copy_provider_id = None
            return _set(db, message, "failed", problem)

        # Step 5: the verified copy is in place; remove the tracked original for good.
        if original_id != clean_id:
            gmail.delete(original_id)
        return _set(db, message, "cleaned")
    except (GmailError, CleaningError, ValueError, LookupError, UnicodeError) as exc:
        db.rollback()
        logger.warning("sent-copy cleaning failed for %s: %s", message_id, exc)
        message = db.get(Message, message_id)
        # Keep `inserted` so a retry finishes the job rather than starting over.
        status = "inserted" if message.sent_copy_status == "inserted" else "failed"
        return _set(db, message, status, str(exc))


def run_with_retries(message_id: uuid.UUID) -> None:
    """Background entry point: retry while the message has not reached Sent yet."""
    for delay in get_settings().sent_copy_retry_delays:
        time.sleep(delay)
        try:
            with SessionLocal() as db:
                status = clean_sent_copy(db, message_id)
        except Exception:
            logger.exception("sent-copy cleaning crashed for %s", message_id)
            return
        if status in ("cleaned", "skipped"):
            return
