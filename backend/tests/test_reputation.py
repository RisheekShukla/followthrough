from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import func, select, update

from app.core.config import Settings, get_settings
from app.models import AuditLog, EngagementEvent, Message, TrackedLink
from app.services import maintenance, reputation

GOOD = "https://example.org/deck"
BAD = "https://phish.example/login"
CLICK = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36"
    ),
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-User": "?1",
}


@pytest.fixture
def safe_browsing(monkeypatch):
    """Turn the check on with a fake Google: `flagged` is what it reports, `calls` what it saw."""

    class Fake:
        flagged: set[str] = set()
        calls: list[list[str]] = []
        error: Exception | None = None

    fake = Fake()
    fake.flagged, fake.calls = set(), []

    def lookup(urls, timeout):
        fake.calls.append(list(urls))
        if fake.error:
            raise fake.error
        return fake.flagged & set(urls)

    monkeypatch.setattr(get_settings(), "safe_browsing_api_key", "test-key")
    monkeypatch.setattr(reputation, "_lookup", lookup)
    monkeypatch.setattr(reputation, "_cache", {})
    monkeypatch.setattr(maintenance, "_last_recheck", 0.0)
    return fake


def register(client, headers, key, urls):
    return client.post(
        "/v1/tracked-messages",
        headers=headers,
        json={
            "idempotency_key": key,
            "account_address": "sender@example.com",
            "recipient_address": "recipient@example.org",
            "links": [{"url": url, "text": "click here"} for url in urls],
        },
    )


def test_check_is_off_without_a_key(client, alice, monkeypatch):
    def explode(*_):
        raise AssertionError("no lookup may happen without a key")

    monkeypatch.setattr(reputation, "_lookup", explode)
    assert get_settings().safe_browsing_api_key is None
    body = register(client, alice, "rep-off-1", [BAD]).json()
    assert len(body["links"]) == 1


def test_flagged_link_is_left_untracked_and_the_rest_are_tracked(client, db, alice, safe_browsing):
    safe_browsing.flagged = {BAD}
    response = register(client, alice, "rep-flag-1", [GOOD, BAD, "mailto:x@example.org"])
    assert response.status_code == 201  # the message itself is still tracked
    body = response.json()

    assert [(link["position"], link["url"]) for link in body["links"]] == [(0, GOOD)]
    assert [(s["position"], s["reason"]) for s in body["skipped_links"]] == [
        (1, "unsafe_destination"),
        (2, "not_a_web_link"),
    ]
    # Only links that passed our own rules are sent for lookup, in one request.
    assert safe_browsing.calls == [[GOOD, BAD]]
    # Recorded for abuse review, with the host only.
    log = db.scalar(select(AuditLog).where(AuditLog.action == "unsafe_link_not_tracked"))
    assert log.detail == {"hosts": ["phish.example"]}

    # A replay of the same request gives the same answer.
    replay = register(client, alice, "rep-flag-1", [GOOD, BAD, "mailto:x@example.org"]).json()
    assert replay["skipped_links"] == body["skipped_links"]


@pytest.mark.parametrize(
    "error",
    [httpx.ConnectTimeout("slow"), httpx.HTTPStatusError("500", request=None, response=None)],
)
def test_a_failed_lookup_never_stops_tracking(client, alice, safe_browsing, error):
    safe_browsing.error = error
    body = register(client, alice, "rep-fail-1", [GOOD, BAD]).json()
    assert len(body["links"]) == 2 and body["skipped_links"] == []


def test_answers_are_remembered_but_failures_are_not(safe_browsing):
    safe_browsing.flagged = {BAD}
    assert reputation.unsafe_urls([GOOD, BAD, GOOD]) == {BAD}
    assert reputation.unsafe_urls([BAD, GOOD]) == {BAD}
    assert safe_browsing.calls == [[GOOD, BAD]]  # second answer came from memory

    safe_browsing.error = httpx.ConnectTimeout("slow")
    assert reputation.unsafe_urls(["https://new.example/"]) == set()
    safe_browsing.error = None
    reputation.unsafe_urls(["https://new.example/"])
    assert safe_browsing.calls[-2:] == [["https://new.example/"], ["https://new.example/"]]


def test_large_sets_are_split_to_the_api_limit(safe_browsing):
    urls = [f"https://example.org/{n}" for n in range(1100)]
    reputation.unsafe_urls(urls)
    assert [len(call) for call in safe_browsing.calls] == [500, 500, 100]


def test_sweep_disables_a_link_that_is_flagged_after_sending(client, db, alice, safe_browsing):
    body = register(client, alice, "rep-sweep-1", [GOOD, BAD]).json()
    client.patch(
        f"/v1/tracked-messages/{body['message_id']}/status", json={"status": "sent"}, headers=alice
    )
    db.execute(update(Message).values(sent_at=datetime.now(UTC) - timedelta(hours=1)))
    db.commit()
    good, bad = (
        link["tracked_url"].removeprefix("http://localhost:8000") for link in body["links"]
    )
    assert client.get(bad, headers=CLICK, follow_redirects=False).status_code == 302

    safe_browsing.flagged = {BAD}
    reputation._cache.clear()  # the earlier "clean" answer has aged out
    result = maintenance.sweep(db, clean=lambda *_: None, recheck_links=True)

    assert result["links_disabled"] == 1
    recorded = db.scalar(select(func.count()).select_from(EngagementEvent))
    assert client.get(bad, headers=CLICK, follow_redirects=False).status_code == 410
    assert client.get(good, headers=CLICK, follow_redirects=False).status_code == 302
    # The click on the disabled link recorded nothing; the one on the good link did.
    assert db.scalar(select(func.count()).select_from(EngagementEvent)) == recorded + 1
    db.expire_all()
    assert db.scalars(select(TrackedLink.enabled).order_by(TrackedLink.position)).all() == [
        True,
        False,
    ]
    assert db.scalar(select(AuditLog.detail).where(AuditLog.action == "unsafe_link_disabled")) == {
        "host": "phish.example"
    }
    # Already disabled links are not looked up or logged again.
    assert maintenance.sweep(db, clean=lambda *_: None, recheck_links=True)["links_disabled"] == 0


def test_sweep_rechecks_on_its_own_schedule(client, db, alice, safe_browsing, monkeypatch):
    register(client, alice, "rep-sched-1", [GOOD])
    safe_browsing.calls.clear()
    reputation._cache.clear()

    maintenance.sweep(db, clean=lambda *_: None)  # first sweep after start: checks
    maintenance.sweep(db, clean=lambda *_: None)  # five minutes later: not due yet
    assert len(safe_browsing.calls) == 1


def test_production_requires_https_addresses():
    base = {
        "environment": "production",
        "secret_key": "s" * 32,
        "token_key": "t" * 32,
        "recipient_hmac_key": "h" * 32,
        "recipient_enc_key": "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=",
        "allowed_extension_ids": ["a" * 32],
        "dev_login_enabled": False,
        "google_client_secrets_file": None,
    }
    good = {"public_base_url": "https://t.example.com", "dashboard_url": "https://app.example.com"}
    assert Settings(**base, **good).is_production
    for name in good:
        with pytest.raises(ValueError, match="https"):
            Settings(**base, **{**good, name: "http://insecure.example.com"})
