from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update

from app.core.auth import issue_extension_code
from app.core.config import get_settings
from app.models import AuthSession, EngagementEvent, Message
from app.services.gmail import GMAIL_SCOPE, store_gmail_grant

GMAIL_PROXY = "Mozilla/5.0 (via ggpht.com GoogleImageProxy)"
EXTENSION_URL = "https://abcdefghijklmnopabcdefghijklmnop.chromiumapp.org/"


# --- Extension sign-in ----------------------------------------------------------------------


def test_code_is_exchanged_once_for_a_working_token(client, db, alice):
    code = issue_extension_code(db, "dev:alice@example.com")

    first = client.post("/v1/auth/extension/token", json={"code": code})
    assert first.status_code == 200
    assert first.json()["email"] == "alice@example.com"
    headers = {"Authorization": f"Bearer {first.json()['token']}"}
    assert client.get("/v1/me", headers=headers).json()["email"] == "alice@example.com"

    assert client.post("/v1/auth/extension/token", json={"code": code}).status_code == 400


def test_code_cannot_be_used_as_a_session_token(client, db, alice):
    code = issue_extension_code(db, "dev:alice@example.com")
    assert client.get("/v1/me", headers={"Authorization": f"Bearer {code}"}).status_code == 401


def test_expired_and_unknown_codes_are_rejected(client, db, alice):
    code = issue_extension_code(db, "dev:alice@example.com")
    db.execute(
        update(AuthSession)
        .where(AuthSession.kind == "extension")
        .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    db.commit()
    assert client.post("/v1/auth/extension/token", json={"code": code}).status_code == 400
    assert client.post("/v1/auth/extension/token", json={"code": "x" * 43}).status_code == 400


def test_sign_in_only_redirects_to_an_extension_address(client, monkeypatch):
    start = "/v1/auth/extension/start"
    for bad in (
        "https://evil.example/",
        "https://abcdefghijklmnopabcdefghijklmnop.chromiumapp.org.evil.example/",
        "http://abcdefghijklmnopabcdefghijklmnop.chromiumapp.org/",
        "https://short.chromiumapp.org/",
        "https://abcdefghijklmnopabcdefghijklmnop.chromiumapp.org/?next=https://evil.example",
    ):
        response = client.get(start, params={"redirect_uri": bad}, follow_redirects=False)
        assert response.status_code == 400, bad

    # When an allow-list is configured, other extensions are refused.
    monkeypatch.setattr(get_settings(), "allowed_extension_ids", ["p" * 32])
    response = client.get(start, params={"redirect_uri": EXTENSION_URL}, follow_redirects=False)
    assert response.status_code == 400


def test_me_reports_whether_gmail_is_connected(client, db, alice):
    assert client.get("/v1/me", headers=alice).json()["gmail_connected"] is False
    store_gmail_grant(db, "dev:alice@example.com", "alice@example.com", "refresh", GMAIL_SCOPE)
    assert client.get("/v1/me", headers=alice).json()["gmail_connected"] is True


# --- Sender is viewing their own message ----------------------------------------------------


def register_sent(client, headers, db, key="draft-view-1"):
    body = client.post(
        "/v1/tracked-messages",
        headers=headers,
        json={
            "idempotency_key": key,
            "account_address": "alice@example.com",
            "recipient_address": "recipient@example.org",
        },
    ).json()
    client.patch(
        f"/v1/tracked-messages/{body['message_id']}/status",
        json={"status": "sent"},
        headers=headers,
    )
    db.execute(update(Message).values(sent_at=datetime.now(UTC) - timedelta(hours=1)))
    db.commit()
    pixel = body["pixel_url"].removeprefix("http://localhost:8000")
    return pixel, pixel.rsplit("/", 1)[1].removesuffix(".png")


def labels(db):
    db.expire_all()
    rows = db.scalars(select(EngagementEvent).order_by(EngagementEvent.received_at_utc)).all()
    return [(e.classification, e.classification_reason) for e in rows]


def report_view(client, headers, token):
    return client.post(
        "/v1/tracked-messages/sender-view", json={"tokens": [token]}, headers=headers
    )


def test_open_after_the_sender_view_report_is_not_counted_as_the_recipient(client, db, alice):
    pixel, token = register_sent(client, alice, db)
    assert report_view(client, alice, token).json() == {"matched": 1}
    client.get(pixel, headers={"User-Agent": GMAIL_PROXY})
    assert labels(db) == [("likely_automated", "sender_view")]


def test_open_just_before_the_report_is_relabelled(client, db, alice):
    pixel, token = register_sent(client, alice, db)
    client.get(pixel, headers={"User-Agent": GMAIL_PROXY})
    assert labels(db) == [("observed", "gmail_image_proxy")]

    report_view(client, alice, token)
    assert labels(db) == [("likely_automated", "sender_view")]


def test_older_opens_and_later_opens_still_count(client, db, alice):
    pixel, token = register_sent(client, alice, db)
    client.get(pixel, headers={"User-Agent": GMAIL_PROXY})
    db.execute(
        update(EngagementEvent).values(occurred_at_utc=datetime.now(UTC) - timedelta(minutes=30))
    )
    db.commit()

    report_view(client, alice, token)
    assert labels(db) == [("observed", "gmail_image_proxy")]  # the recipient's earlier open stays

    db.execute(
        update(Message).values(sender_viewing_until=datetime.now(UTC) - timedelta(seconds=1))
    )
    db.commit()
    client.get(pixel, headers={"User-Agent": GMAIL_PROXY})
    assert labels(db)[-1] == ("observed", "gmail_image_proxy")  # window over: counts again


def test_another_workspace_cannot_suppress_someone_elses_opens(client, db, alice, bob):
    pixel, token = register_sent(client, alice, db)
    assert report_view(client, bob, token).json() == {"matched": 0}
    assert report_view(client, bob, "unknown-token").json() == {"matched": 0}
    client.get(pixel, headers={"User-Agent": GMAIL_PROXY})
    assert labels(db) == [("observed", "gmail_image_proxy")]


def test_sender_view_requires_a_session(client):
    response = client.post("/v1/tracked-messages/sender-view", json={"tokens": ["abc"]})
    assert response.status_code == 401
