from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.api.public.tracking import PIXEL
from app.core.db import get_db
from app.main import app
from app.models import EngagementEvent, Message, TrackedLink, Usage

CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36"
)
GMAIL_PROXY = (
    "Mozilla/5.0 (Windows NT 5.1; rv:11.0) Gecko Firefox/11.0 (via ggpht.com GoogleImageProxy)"
)
BROWSER_CLICK = {
    "User-Agent": CHROME,
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-User": "?1",
}
DESTINATION = "https://example.org/deck?id=1"


def path(url: str) -> str:
    return url.removeprefix("http://localhost:8000")


@pytest.fixture
def tracked(client, alice):
    """A registered message with one tracked link, still `prepared`."""
    body = client.post(
        "/v1/tracked-messages",
        headers=alice,
        json={
            "idempotency_key": "draft-public-1",
            "account_address": "alice@example.com",
            "recipient_address": "recipient@example.org",
            "links": [{"url": DESTINATION, "text": "our deck"}],
        },
    ).json()
    return {
        "id": body["message_id"],
        "pixel": path(body["pixel_url"]),
        "link": path(body["links"][0]["tracked_url"]),
    }


def mark_sent(client, headers, db, tracked, minutes_ago=30):
    client.patch(
        f"/v1/tracked-messages/{tracked['id']}/status", json={"status": "sent"}, headers=headers
    )
    db.execute(update(Message).values(sent_at=datetime.now(UTC) - timedelta(minutes=minutes_ago)))
    db.commit()


def age_draft(db, minutes):
    db.execute(update(Message).values(created_at=datetime.now(UTC) - timedelta(minutes=minutes)))
    db.commit()


def events(db):
    db.expire_all()
    rows = db.scalars(select(EngagementEvent).order_by(EngagementEvent.received_at_utc)).all()
    return [(e.event_type, e.classification, e.classification_reason, e.source) for e in rows]


def assert_is_pixel(response):
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == PIXEL
    assert response.content.startswith(b"\x89PNG\r\n\x1a\n")
    assert "no-store" in response.headers["cache-control"]


# --- Open pixel -----------------------------------------------------------------------------


def test_pixel_records_a_labelled_open_for_a_sent_message(client, db, alice, tracked):
    mark_sent(client, alice, db, tracked)
    assert_is_pixel(client.get(tracked["pixel"], headers={"User-Agent": GMAIL_PROXY}))
    assert_is_pixel(client.get(tracked["pixel"], headers={"User-Agent": "Mozilla/5.0"}))
    assert events(db) == [
        ("open", "observed", "gmail_image_proxy", "pixel"),
        ("open", "likely_automated", "apple_mail_privacy_protection", "pixel"),
    ]


def test_pixel_ignores_the_senders_own_view_of_a_fresh_draft(client, db, alice, tracked):
    assert_is_pixel(client.get(tracked["pixel"], headers={"User-Agent": GMAIL_PROXY}))
    assert events(db) == []
    assert db.scalar(select(Message.status)) == "prepared"


def test_event_on_an_old_prepared_message_infers_the_send(client, db, alice, tracked):
    age_draft(db, minutes=10)
    assert_is_pixel(client.get(tracked["pixel"], headers={"User-Agent": GMAIL_PROXY}))

    db.expire_all()
    message = db.scalar(select(Message))
    assert (message.status, message.status_source) == ("sent", "inferred")
    assert message.sent_at is not None
    assert db.scalar(select(Usage.usage_count)) == 1
    assert events(db) == [("open", "observed", "gmail_image_proxy", "pixel")]

    # A later confirmation from the extension changes nothing and is not double counted.
    client.patch(
        f"/v1/tracked-messages/{tracked['id']}/status", json={"status": "sent"}, headers=alice
    )
    db.expire_all()
    assert db.scalar(select(Usage.usage_count)) == 1


def test_pixel_ignores_cancelled_messages(client, db, alice, tracked):
    client.patch(
        f"/v1/tracked-messages/{tracked['id']}/status", json={"status": "cancelled"}, headers=alice
    )
    age_draft(db, minutes=10)
    assert_is_pixel(client.get(tracked["pixel"], headers={"User-Agent": GMAIL_PROXY}))
    assert events(db) == []
    assert db.scalar(select(Message.status)) == "cancelled"


@pytest.mark.parametrize("token", ["unknown-token", "x" * 500, "..%2f..%2fetc"])
def test_pixel_looks_identical_for_unknown_tokens(client, db, token):
    assert_is_pixel(client.get(f"/p/{token}.png"))
    assert events(db) == []


# --- Link redirect --------------------------------------------------------------------------


def test_redirect_goes_to_the_stored_destination_and_records_a_click(client, db, alice, tracked):
    mark_sent(client, alice, db, tracked)
    response = client.get(tracked["link"], headers=BROWSER_CLICK, follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == DESTINATION
    assert response.headers["referrer-policy"] == "no-referrer"
    assert "no-store" in response.headers["cache-control"]
    assert events(db) == [("click", "observed", "browser_navigation", "redirect")]
    assert db.scalar(select(EngagementEvent.link_id)) == db.scalar(select(TrackedLink.id))


def test_http_destination_is_redirected_to_exactly_as_registered(client, db, alice):
    body = client.post(
        "/v1/tracked-messages",
        headers=alice,
        json={
            "idempotency_key": "draft-http-1",
            "account_address": "alice@example.com",
            "recipient_address": "recipient@example.org",
            "links": [{"url": "http://www.example.org/old-site", "text": "our website"}],
        },
    ).json()
    response = client.get(path(body["links"][0]["tracked_url"]), follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "http://www.example.org/old-site"  # not upgraded


def test_redirect_cannot_be_steered_by_the_request(client, db, alice, tracked):
    """No open redirect: parameters and headers never change the destination."""
    mark_sent(client, alice, db, tracked)
    evil = "https://evil.example/phish"
    for suffix in (f"?url={evil}", f"?next={evil}&redirect={evil}", f"?destination={evil}"):
        response = client.get(
            tracked["link"] + suffix,
            headers={**BROWSER_CLICK, "X-Forwarded-Host": "evil.example", "Referer": evil},
            follow_redirects=False,
        )
        assert response.status_code == 302
        assert response.headers["location"] == DESTINATION


def test_scanner_click_redirects_but_is_labelled_automated(client, db, alice, tracked):
    mark_sent(client, alice, db, tracked)
    response = client.get(
        tracked["link"], headers={"User-Agent": "Barracuda Sentinel"}, follow_redirects=False
    )
    assert response.status_code == 302
    assert events(db) == [("click", "likely_automated", "automation_user_agent", "redirect")]


def test_click_seconds_after_an_observed_send_is_labelled_automated(client, db, alice, tracked):
    mark_sent(client, alice, db, tracked, minutes_ago=0)
    client.get(tracked["link"], headers=BROWSER_CLICK, follow_redirects=False)
    assert events(db) == [("click", "likely_automated", "too_soon_after_send", "redirect")]


def test_head_request_redirects_without_recording(client, db, alice, tracked):
    mark_sent(client, alice, db, tracked)
    response = client.head(tracked["link"], headers=BROWSER_CLICK, follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == DESTINATION
    assert events(db) == []


def test_link_on_a_fresh_draft_still_resolves_but_records_nothing(client, db, alice, tracked):
    response = client.get(tracked["link"], headers=BROWSER_CLICK, follow_redirects=False)
    assert response.status_code == 302
    assert events(db) == []
    assert db.scalar(select(Message.status)) == "prepared"


def test_click_on_an_old_prepared_message_infers_the_send(client, db, alice, tracked):
    age_draft(db, minutes=10)
    client.get(tracked["link"], headers=BROWSER_CLICK, follow_redirects=False)
    db.expire_all()
    assert db.scalar(select(Message.status_source)) == "inferred"
    # The send time is unknown for an inferred send, so the timing rule does not apply.
    assert events(db) == [("click", "observed", "browser_navigation", "redirect")]


def test_unknown_and_disabled_links_show_a_neutral_page(client, db, alice, tracked):
    unknown = client.get("/r/not-a-real-token", follow_redirects=False)
    assert unknown.status_code == 404
    assert "location" not in unknown.headers
    assert "not available" in unknown.text
    assert client.get("/r/" + "x" * 500, follow_redirects=False).status_code == 404
    assert client.get("/r/a/b%2f../c", follow_redirects=False).status_code == 404

    mark_sent(client, alice, db, tracked)
    db.execute(update(TrackedLink).values(enabled=False))
    db.commit()
    disabled = client.get(tracked["link"], headers=BROWSER_CLICK, follow_redirects=False)
    assert disabled.status_code == 410
    assert "location" not in disabled.headers
    assert DESTINATION not in disabled.text
    assert events(db) == []


# --- Failure behaviour ----------------------------------------------------------------------


class BrokenSession:
    """Stands in for a database that is down."""

    def _fail(self, *args, **kwargs):
        raise ConnectionError("database unavailable")

    scalar = execute = commit = add = rollback = _fail


@pytest.fixture
def database_down(client):
    app.dependency_overrides[get_db] = lambda: BrokenSession()
    yield
    # `client` restores the overrides on teardown.


def test_pixel_still_answers_when_the_database_is_down(client, tracked, database_down):
    assert_is_pixel(client.get(tracked["pixel"], headers={"User-Agent": GMAIL_PROXY}))


def test_redirect_shows_the_neutral_page_when_the_database_is_down(client, tracked, database_down):
    response = client.get(tracked["link"], headers=BROWSER_CLICK, follow_redirects=False)
    assert response.status_code == 503
    assert "location" not in response.headers


def test_redirect_still_works_when_recording_the_click_fails(
    client, db, alice, tracked, monkeypatch
):
    mark_sent(client, alice, db, tracked)

    def boom(*args, **kwargs):
        raise RuntimeError("event store unavailable")

    monkeypatch.setattr("app.api.public.tracking._record", boom)
    response = client.get(tracked["link"], headers=BROWSER_CLICK, follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == DESTINATION
    assert events(db) == []
