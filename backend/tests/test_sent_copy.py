import email
from email import policy
from email.message import EmailMessage

import pytest
from sqlalchemy import select

from app.core.security import decrypt_secret
from app.models import ConnectedAccount, Message
from app.services.gmail import (
    GMAIL_SCOPE,
    GmailError,
    GmailNotConnected,
    GmailNotFound,
    store_gmail_grant,
)
from app.services.sent_copy import CleaningError, build_clean_copy, clean_sent_copy, contains_token

DESTINATION = "https://example.org/deck?id=1&ref=mail"


def make_mime(pixel_url: str, tracked_url: str, attachment: bool = False) -> bytes:
    """A message shaped like Gmail's: plain + HTML alternatives, quoted-printable, long lines."""
    message = EmailMessage()
    message["From"] = "Alice Example <alice@example.com>"
    message["To"] = "recipient@example.org"
    message["Subject"] = "Proposal — née “quoted” ✓"
    message["Date"] = "Mon, 28 Dec 2026 10:00:00 +0530"
    message["Message-ID"] = "<CAExample123@mail.gmail.com>"
    message.set_content(
        f"Hi,\n\nHere is our deck <{tracked_url}> — thanks!\n", cte="quoted-printable"
    )
    message.add_alternative(
        '<div dir="ltr">Hi,<br><br>Here is <a href="'
        + tracked_url
        + '">our deck</a> — thanks!<br>'
        + "A long line that forces a soft line break in quoted-printable. " * 4
        + f'<img src="{pixel_url}" width="1" height="1" alt="" style="display:none"></div>',
        subtype="html",
        cte="quoted-printable",
    )
    if attachment:
        message.add_attachment(
            b"%PDF-1.4 fake pdf bytes", maintype="application", subtype="pdf", filename="deck.pdf"
        )
    return message.as_bytes(policy=policy.SMTP)


def parts(raw: bytes) -> dict[str, str]:
    message = email.message_from_bytes(raw, policy=policy.default)
    return {
        part.get_content_type(): part.get_content()
        for part in message.walk()
        if not part.is_multipart() and part.get_content_maintype() == "text"
    }


# --- Pure cleaning --------------------------------------------------------------------------

PIXEL_TOKEN = "PiXeLtOkEn_-0123456789abcdefghijklmnopqrstuv"
PIXEL_URL = f"http://localhost:8000/p/{PIXEL_TOKEN}.png"
TRACKED_URL = "http://localhost:8000/r/LiNkToKeN_-0123456789abcdefghijklmnopqrstuv"


def test_clean_copy_removes_the_pixel_and_restores_links():
    raw = make_mime(PIXEL_URL, TRACKED_URL)
    assert contains_token(raw, PIXEL_TOKEN)  # found even though the body is quoted-printable

    cleaned = build_clean_copy(raw, PIXEL_TOKEN, {TRACKED_URL: DESTINATION})
    body = parts(cleaned)

    assert "<img" not in body["text/html"]
    assert "/p/" not in body["text/html"] and "/r/" not in body["text/html"]
    assert 'href="https://example.org/deck?id=1&amp;ref=mail"' in body["text/html"]
    assert f"<{DESTINATION}>" in body["text/plain"]
    assert "our deck</a> — thanks!" in body["text/html"]


def test_clean_copy_keeps_headers_and_attachments():
    cleaned = build_clean_copy(
        make_mime(PIXEL_URL, TRACKED_URL, attachment=True), PIXEL_TOKEN, {TRACKED_URL: DESTINATION}
    )
    message = email.message_from_bytes(cleaned, policy=policy.default)
    assert message["Subject"] == "Proposal — née “quoted” ✓"
    assert message["Date"] == "Mon, 28 Dec 2026 10:00:00 +0530"
    assert message["Message-ID"] == "<CAExample123@mail.gmail.com>"
    assert message["To"] == "recipient@example.org"
    attachment = next(message.iter_attachments())
    assert attachment.get_filename() == "deck.pdf"
    assert attachment.get_content() == b"%PDF-1.4 fake pdf bytes"


def test_clean_copy_refuses_to_return_a_half_cleaned_message():
    # The pixel address appears somewhere the cleaner does not know how to remove (not an
    # <img> tag). It must raise instead of saving a copy that still tracks.
    message = EmailMessage()
    message["To"] = "recipient@example.org"
    message["Subject"] = "Odd one"
    message.set_content(f'<p>See <a href="{PIXEL_URL}">this</a></p>', subtype="html")
    with pytest.raises(CleaningError):
        build_clean_copy(message.as_bytes(policy=policy.SMTP), PIXEL_TOKEN, {})


# --- Full flow against a fake Gmail ---------------------------------------------------------


class FakeGmail:
    def __init__(self):
        self.messages: dict[str, dict] = {}
        self.calls: list[str] = []
        self.fail_on: str | None = None
        self._next = 1

    def add(self, raw, labels=("SENT",), thread="thread-1"):
        message_id = f"m{self._next}"
        self._next += 1
        self.messages[message_id] = {"raw": raw, "labels": list(labels), "thread": thread}
        return message_id

    def _step(self, name):
        self.calls.append(name)
        if self.fail_on == name:
            raise GmailError(f"simulated failure in {name}")

    def search(self, query, max_results=10):
        self._step("search")
        assert "in:sent" in query and "to:recipient@example.org" in query
        return [m for m, v in self.messages.items() if "TRASH" not in v["labels"]]

    def get_raw(self, message_id):
        self._step("get_raw")
        if message_id not in self.messages:
            raise GmailNotFound("Gmail GET failed (404)")
        item = self.messages[message_id]
        return item["raw"], item["labels"], item["thread"]

    def get_labels(self, message_id):
        self._step("get_labels")
        item = self.messages[message_id]
        return item["labels"], item["thread"]

    def insert(self, raw, thread_id, label_ids):
        self._step("insert")
        return self.add(raw, label_ids, thread_id)

    def trash(self, message_id):
        self._step("trash")
        self.messages[message_id]["labels"] = ["TRASH"]

    def delete(self, message_id):
        self._step("delete")
        del self.messages[message_id]


@pytest.fixture
def sent(client, db, alice):
    """A sent tracked message whose account has Gmail connected, plus the fake mailbox."""
    body = client.post(
        "/v1/tracked-messages",
        headers=alice,
        json={
            "idempotency_key": "draft-sentcopy-1",
            "account_address": "alice@example.com",
            "recipient_address": "recipient@example.org",
            "links": [{"url": DESTINATION, "text": "our deck"}],
        },
    ).json()
    client.patch(
        f"/v1/tracked-messages/{body['message_id']}/status", json={"status": "sent"}, headers=alice
    )
    store_gmail_grant(db, "dev:alice@example.com", "alice@example.com", "refresh-abc", GMAIL_SCOPE)

    gmail = FakeGmail()
    return {
        "id": body["message_id"],
        "gmail": gmail,
        "mime": make_mime(body["pixel_url"], body["links"][0]["tracked_url"]),
        "mime_with_attachment": make_mime(
            body["pixel_url"], body["links"][0]["tracked_url"], attachment=True
        ),
        "pixel_token": body["pixel_url"].rsplit("/", 1)[1].removesuffix(".png"),
        "run": lambda: clean_sent_copy(db, body["message_id"], lambda account: gmail),
    }


def state(db):
    db.expire_all()
    message = db.scalar(select(Message))
    return message.sent_copy_status, message.clean_copy_provider_id


def in_sent(gmail):
    return [m for m, v in gmail.messages.items() if "SENT" in v["labels"]]


def test_grant_is_stored_encrypted(db, sent):
    account = db.scalar(select(ConnectedAccount))
    assert b"refresh-abc" not in account.refresh_token_encrypted
    assert decrypt_secret(account.refresh_token_encrypted) == "refresh-abc"
    assert account.granted_scopes == GMAIL_SCOPE


def test_original_is_replaced_by_a_clean_copy(db, sent):
    gmail = sent["gmail"]
    original = gmail.add(sent["mime"], labels=("SENT", "IMPORTANT"), thread="thread-9")
    other = gmail.add(make_mime("http://localhost:8000/p/OtherToken.png", "https://example.org/x"))

    assert sent["run"]() == "cleaned"

    assert original not in gmail.messages  # deleted for good, so no "deleted message" bar
    clean_id = state(db)[1]
    clean = gmail.messages[clean_id]
    assert clean["labels"] == ["SENT", "IMPORTANT"] and clean["thread"] == "thread-9"
    assert not contains_token(clean["raw"], sent["pixel_token"])
    assert "/r/" not in parts(clean["raw"])["text/html"]
    # The unrelated message in Sent was only read, never changed.
    assert in_sent(gmail) == [other, clean_id]
    assert "trash" not in gmail.calls
    # The saved copy is downloaded and checked before the original is deleted.
    assert gmail.calls.index("insert") < len(gmail.calls) - 2
    assert gmail.calls[-2:] == ["get_raw", "delete"]


def test_running_again_does_nothing(db, sent):
    sent["gmail"].add(sent["mime"])
    sent["run"]()
    calls = len(sent["gmail"].calls)
    assert sent["run"]() == "cleaned"
    assert len(sent["gmail"].calls) == calls


def test_message_not_in_sent_yet_is_left_for_a_retry(db, sent):
    assert sent["run"]() == "not_found"
    assert "insert" not in sent["gmail"].calls and "delete" not in sent["gmail"].calls

    sent["gmail"].add(sent["mime"])  # the Undo Send window has passed
    assert sent["run"]() == "cleaned"


@pytest.mark.parametrize("step", ["search", "get_raw", "insert"])
def test_failure_before_the_copy_is_saved_leaves_the_original_untouched(db, sent, step):
    gmail = sent["gmail"]
    original = gmail.add(sent["mime"])
    gmail.fail_on = step

    assert sent["run"]() == "failed"
    assert gmail.messages[original] == {
        "raw": sent["mime"],
        "labels": ["SENT"],
        "thread": "thread-1",
    }
    assert "delete" not in gmail.calls


def corrupt_on_insert(gmail, change):
    real_insert = gmail.insert

    def insert(raw, thread_id, label_ids):
        return real_insert(*change(raw, thread_id, label_ids))

    gmail.insert = insert


@pytest.mark.parametrize(
    ("name", "change"),
    [
        ("body altered", lambda raw, t, labels: (raw.replace(b"thanks", b"thnks"), t, labels)),
        ("truncated", lambda raw, t, labels: (raw[: len(raw) // 2], t, labels)),
        ("not in Sent", lambda raw, t, labels: (raw, t, ["INBOX"])),
        ("wrong conversation", lambda raw, t, labels: (raw, "another-thread", labels)),
    ],
)
def test_original_is_kept_when_the_saved_copy_does_not_match(db, sent, name, change):
    gmail = sent["gmail"]
    original = gmail.add(sent["mime"])
    corrupt_on_insert(gmail, change)

    assert sent["run"]() == "failed", name
    assert gmail.messages[original]["labels"] == ["SENT"]
    assert "delete" not in gmail.calls
    # The bad copy is moved out of Sent so the sender does not see a duplicate.
    assert in_sent(gmail) == [original]
    assert state(db) == ("failed", None)


def test_attachment_must_survive_for_the_copy_to_be_trusted(client, db, alice, sent):
    gmail = sent["gmail"]
    with_attachment = sent["mime_with_attachment"]
    original = gmail.add(with_attachment)
    corrupt_on_insert(
        gmail, lambda raw, t, labels: (raw.replace(b"JVBERi0", b"XXXXXXX"), t, labels)
    )

    assert sent["run"]() == "failed"
    assert original in gmail.messages

    gmail.insert = FakeGmail.insert.__get__(gmail)
    assert sent["run"]() == "cleaned"
    clean = email.message_from_bytes(gmail.messages[state(db)[1]]["raw"], policy=policy.default)
    assert next(clean.iter_attachments()).get_content() == b"%PDF-1.4 fake pdf bytes"


def test_retry_after_a_crash_finishes_without_a_second_copy(db, sent):
    gmail = sent["gmail"]
    original = gmail.add(sent["mime"])
    gmail.fail_on = "delete"
    assert sent["run"]() == "inserted"
    assert original in gmail.messages

    gmail.fail_on = None
    assert sent["run"]() == "cleaned"
    assert gmail.calls.count("insert") == 1
    assert original not in gmail.messages
    assert len(in_sent(gmail)) == 1


def test_delete_that_errors_but_went_through_is_recognised_on_retry(db, sent):
    """Seen on a real mailbox: Gmail answered 500 to a delete. If it deleted anyway, the retry
    must finish cleanly instead of failing forever on the missing original."""
    gmail = sent["gmail"]
    original = gmail.add(sent["mime"])
    real_delete = gmail.delete

    def delete_then_error(message_id):
        real_delete(message_id)
        raise GmailError("Gmail DELETE failed (500)")

    gmail.delete = delete_then_error
    assert sent["run"]() == "inserted"
    assert original not in gmail.messages

    assert sent["run"]() == "cleaned"
    assert gmail.calls.count("insert") == 1
    assert len(in_sent(gmail)) == 1


def test_cancelled_and_unconnected_messages_are_skipped(client, db, alice, sent):
    def not_connected(account):
        raise GmailNotConnected("Gmail is not connected for this account")

    assert clean_sent_copy(db, sent["id"], not_connected) == "skipped"

    db.execute(Message.__table__.update().values(sent_copy_status=None))
    db.commit()
    client.patch(
        f"/v1/tracked-messages/{sent['id']}/status", json={"status": "cancelled"}, headers=alice
    )
    assert sent["run"]() == "skipped"
    assert sent["gmail"].calls == []
