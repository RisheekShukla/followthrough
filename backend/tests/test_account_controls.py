from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, text, update

from app.core.config import get_settings
from app.models import (
    AuditLog,
    AuthSession,
    ConnectedAccount,
    EngagementEvent,
    Message,
    Outcome,
    RecipientBinding,
    Reminder,
    Subscription,
    Suppression,
    TrackedLink,
    Usage,
    User,
    Workspace,
)
from app.services import gmail, maintenance
from app.services.gmail import GMAIL_SCOPE, store_gmail_grant
from app.services.links import link_rejection

GMAIL_PROXY = "Mozilla/5.0 (via ggpht.com GoogleImageProxy)"
CLICK = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36"
    ),
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-User": "?1",
}
DESTINATION = "https://example.org/deck"


def register(client, headers, key, recipient="recipient@example.org", url=DESTINATION):
    return client.post(
        "/v1/tracked-messages",
        headers=headers,
        json={
            "idempotency_key": key,
            "account_address": "sender@example.com",
            "recipient_address": recipient,
            "links": [{"url": url, "text": "our deck"}],
        },
    )


def send(client, headers, db, key, **kwargs):
    """Register and mark sent an hour ago. Returns (message id, pixel path, link path)."""
    body = register(client, headers, key, **kwargs).json()
    client.patch(
        f"/v1/tracked-messages/{body['message_id']}/status",
        json={"status": "sent"},
        headers=headers,
    )
    db.execute(
        update(Message)
        .where(Message.id == body["message_id"])
        .values(sent_at=datetime.now(UTC) - timedelta(hours=2))
    )
    db.commit()
    strip = "http://localhost:8000"
    return (
        body["message_id"],
        body["pixel_url"].removeprefix(strip),
        body["links"][0]["tracked_url"].removeprefix(strip),
    )


def refusal(response):
    assert response.status_code == 403, response.text
    return response.json()["detail"]["code"]


def count(db, model):
    return db.scalar(select(func.count()).select_from(model))


# --- Do-not-track list ----------------------------------------------------------------------


def test_listed_address_is_not_tracked_and_removal_restores_it(client, alice):
    added = client.post("/v1/suppressions", json={"value": " Boss@Client.com "}, headers=alice)
    assert added.status_code == 201
    assert (added.json()["kind"], added.json()["value"]) == ("address", "boss@client.com")

    assert refusal(register(client, alice, "dnt-addr-1", "BOSS@client.com")) == (
        "recipient_not_tracked"
    )
    assert register(client, alice, "dnt-addr-2", "other@client.com").status_code == 201

    again = client.post("/v1/suppressions", json={"value": "boss@client.com"}, headers=alice)
    assert (again.status_code, again.json()["id"]) == (200, added.json()["id"])  # no duplicate

    assert client.delete(f"/v1/suppressions/{added.json()['id']}", headers=alice).status_code == 204
    assert register(client, alice, "dnt-addr-3", "boss@client.com").status_code == 201


def test_listed_domain_covers_its_subdomains_only(client, alice):
    added = client.post("/v1/suppressions", json={"value": "@BigClient.com"}, headers=alice).json()
    assert (added["kind"], added["value"]) == ("domain", "bigclient.com")

    assert refusal(register(client, alice, "dnt-dom-1", "a@bigclient.com")) == (
        "recipient_not_tracked"
    )
    assert refusal(register(client, alice, "dnt-dom-2", "a@mail.bigclient.com")) == (
        "recipient_not_tracked"
    )
    assert register(client, alice, "dnt-dom-3", "a@notbigclient.com").status_code == 201
    assert register(client, alice, "dnt-dom-4", "a@bigclient.com.example.org").status_code == 201

    listed = client.get("/v1/suppressions", headers=alice).json()
    assert [(row["kind"], row["value"]) for row in listed] == [("domain", "bigclient.com")]


def test_bad_values_are_rejected(client, alice):
    for value in ("com", "not a domain", "a@b", "@", "a@@b.com", "http://example.com"):
        response = client.post("/v1/suppressions", json={"value": value}, headers=alice)
        assert response.status_code == 422, value


def test_the_list_is_private_to_its_workspace(client, alice, bob):
    added = client.post("/v1/suppressions", json={"value": "bigclient.com"}, headers=alice).json()

    assert client.get("/v1/suppressions", headers=bob).json() == []
    assert client.delete(f"/v1/suppressions/{added['id']}", headers=bob).status_code == 404
    assert register(client, bob, "dnt-other-1", "a@bigclient.com").status_code == 201  # Bob's rules
    assert len(client.get("/v1/suppressions", headers=alice).json()) == 1


def test_stored_address_is_not_readable_in_the_database(client, db, alice):
    client.post("/v1/suppressions", json={"value": "boss@client.com"}, headers=alice)
    row = db.scalar(select(Suppression))
    assert b"boss" not in row.address_encrypted and "boss" not in row.address_hash


# --- Limits ---------------------------------------------------------------------------------


def test_monthly_limit_refuses_new_tracking_but_not_what_was_accepted(
    client, db, alice, monkeypatch
):
    monkeypatch.setattr(get_settings(), "free_monthly_limit", 2)
    first = register(client, alice, "monthly-1")
    send(client, alice, db, "monthly-2")
    client.patch(
        f"/v1/tracked-messages/{first.json()['message_id']}/status",
        json={"status": "sent"},
        headers=alice,
    )
    db.execute(update(Message).values(sent_at=datetime.now(UTC) - timedelta(hours=2)))
    db.commit()

    assert refusal(register(client, alice, "monthly-3")) == "monthly_limit"
    assert register(client, alice, "monthly-1").status_code == 200  # replay of an accepted draft
    usage = client.get("/v1/account", headers=alice).json()
    assert (usage["plan"], usage["usage"]["used"], usage["usage"]["limit"]) == ("free", 2, 2)

    # Undo Send gives the send back.
    client.patch(
        f"/v1/tracked-messages/{first.json()['message_id']}/status",
        json={"status": "cancelled"},
        headers=alice,
    )
    assert register(client, alice, "monthly-4").status_code == 201


def test_pro_plan_has_its_own_limit(client, db, alice, monkeypatch):
    monkeypatch.setattr(get_settings(), "free_monthly_limit", 1)
    send(client, alice, db, "plan-limit-1")
    assert refusal(register(client, alice, "plan-limit-2")) == "monthly_limit"

    db.execute(update(Subscription).values(plan="pro"))
    db.commit()
    assert register(client, alice, "plan-limit-3").status_code == 201
    assert client.get("/v1/account", headers=alice).json()["usage"]["limit"] == 5000


def test_default_free_limit_is_one_hundred():
    assert get_settings().free_monthly_limit == 100


def test_hourly_limit_counts_recent_sends_only(client, db, alice, monkeypatch):
    monkeypatch.setattr(get_settings(), "hourly_send_limit", 2)
    for n in range(2):
        send(client, alice, db, f"hour-old-{n}")  # two hours ago: outside the window
    assert register(client, alice, "hour-draft-1").status_code == 201

    db.execute(update(Message).values(sent_at=datetime.now(UTC) - timedelta(minutes=5)))
    db.commit()
    assert refusal(register(client, alice, "hour-draft-2")) == "hourly_limit"


def test_limits_are_per_workspace(client, db, alice, bob, monkeypatch):
    monkeypatch.setattr(get_settings(), "free_monthly_limit", 1)
    send(client, alice, db, "tenant-limit-1")
    assert refusal(register(client, alice, "tenant-limit-2")) == "monthly_limit"
    assert register(client, bob, "tenant-limit-3").status_code == 201


# --- Abuse controls -------------------------------------------------------------------------


def test_switched_off_account_tracks_nothing_and_its_links_stop(client, db, alice, bob):
    _, pixel, link = send(client, alice, db, "off-switch-1")
    _, _, bob_link = send(client, bob, db, "off-switch-2")
    workspace_id = db.scalar(
        select(Message.workspace_id).where(Message.idempotency_key == "off-switch-1")
    )
    db.execute(
        update(Workspace)
        .where(Workspace.id == workspace_id)
        .values(tracking_disabled_at=datetime.now(UTC), tracking_disabled_reason="abuse report")
    )
    db.commit()

    assert refusal(register(client, alice, "off-switch-3")) == "account_disabled"
    assert client.get("/v1/account", headers=alice).json()["tracking_disabled"] is True
    assert client.get(link, headers=CLICK, follow_redirects=False).status_code == 410
    image = client.get(pixel, headers={"User-Agent": GMAIL_PROXY})
    assert (image.status_code, image.headers["content-type"]) == (200, "image/png")
    assert count(db, EngagementEvent) == 0

    # Another account is untouched.
    assert client.get(bob_link, headers=CLICK, follow_redirects=False).status_code == 302


@pytest.mark.parametrize(
    "url",
    [
        "http://192.168.1.10/login",
        "https://8.8.8.8/",
        "https://[2001:db8::1]/x",
        "http://localhost/admin",
        "https://intranet/wiki",
        "https://printer.local/",
        "https://build.corp/job",
    ],
)
def test_links_to_addresses_that_are_not_public_sites_are_never_tracked(url):
    assert link_rejection(url, "click here") == "not_a_public_site"


def test_blocked_destination_is_refused_at_registration_and_at_click(
    client, db, alice, monkeypatch
):
    _, _, link = send(client, alice, db, "blocked-1", url="https://login.evil.example/x")
    assert client.get(link, headers=CLICK, follow_redirects=False).status_code == 302

    monkeypatch.setattr(get_settings(), "blocked_link_domains", ["Evil.example"])
    # Already in a sent email: the link now ends at the neutral page and records nothing more.
    before = count(db, EngagementEvent)
    assert client.get(link, headers=CLICK, follow_redirects=False).status_code == 410
    assert count(db, EngagementEvent) == before
    # New drafts: the link is left as the sender wrote it.
    body = register(client, alice, "blocked-2", url="https://evil.example/pay").json()
    assert body["links"] == []
    assert body["skipped_links"][0]["reason"] == "blocked_destination"
    assert link_rejection("https://notevil.example/", "x") is None


# --- Disconnect and delete ------------------------------------------------------------------


def test_disconnecting_gmail_revokes_and_forgets_the_token(client, db, alice, monkeypatch):
    revoked = []
    monkeypatch.setattr(gmail, "revoke_grant", lambda account: revoked.append(account.id) or True)
    store_gmail_grant(db, "dev:alice@example.com", "alice@example.com", "refresh", GMAIL_SCOPE)
    assert client.get("/v1/account", headers=alice).json()["gmail"] == [
        {"address": "alice@example.com", "connected": True}
    ]

    body = client.post("/v1/account/gmail/disconnect", headers=alice).json()
    assert body == {"disconnected": 1, "revoked_at_google": True}
    account = db.scalar(select(ConnectedAccount))
    db.refresh(account)
    assert (account.refresh_token_encrypted, account.state) == (None, "disconnected")
    assert revoked == [account.id]
    assert client.get("/v1/me", headers=alice).json()["gmail_connected"] is False
    assert db.scalar(select(AuditLog.action)) == "gmail_disconnected"
    # Tracking itself still works without Gmail access.
    assert register(client, alice, "after-disconnect-1").status_code == 201


def test_token_is_forgotten_even_if_google_cannot_be_reached(client, db, alice, monkeypatch):
    monkeypatch.setattr(gmail, "revoke_grant", lambda account: False)
    store_gmail_grant(db, "dev:alice@example.com", "alice@example.com", "refresh", GMAIL_SCOPE)
    body = client.post("/v1/account/gmail/disconnect", headers=alice).json()
    assert body == {"disconnected": 1, "revoked_at_google": False}
    assert db.scalar(select(ConnectedAccount.refresh_token_encrypted)) is None


def test_deleting_the_account_removes_everything_of_that_user_only(
    client, db, alice, bob, monkeypatch
):
    monkeypatch.setattr(gmail, "revoke_grant", lambda account: True)
    store_gmail_grant(db, "dev:alice@example.com", "alice@example.com", "refresh", GMAIL_SCOPE)
    message_id, pixel, link = send(client, alice, db, "delete-me-1")
    client.get(pixel, headers={"User-Agent": GMAIL_PROXY})
    client.patch(f"/v1/messages/{message_id}/outcome", json={"outcome": "won"}, headers=alice)
    client.put(
        f"/v1/messages/{message_id}/reminder",
        json={"due_at": datetime.now(UTC).isoformat()},
        headers=alice,
    )
    client.post("/v1/suppressions", json={"value": "bigclient.com"}, headers=alice)
    _, _, bob_link = send(client, bob, db, "keep-me-1")

    # A wrong or missing confirmation changes nothing.
    assert client.request("DELETE", "/v1/account", json={}, headers=alice).status_code == 422
    assert (
        client.request("DELETE", "/v1/account", json={"confirm": "yes"}, headers=alice).status_code
        == 422
    )
    assert count(db, Message) == 2

    response = client.request("DELETE", "/v1/account", json={"confirm": "DELETE"}, headers=alice)
    assert response.json() == {"deleted": True, "revoked_at_google": True}
    db.expire_all()

    emails = db.scalars(select(User.email)).all()
    assert emails == ["bob@example.com"]
    for model, left in (
        (Workspace, 1),
        (Message, 1),
        (RecipientBinding, 1),
        (TrackedLink, 1),
        (EngagementEvent, 0),
        (Outcome, 0),
        (Reminder, 0),
        (Suppression, 0),
        (ConnectedAccount, 1),
        (Subscription, 1),
        (Usage, 1),
    ):
        assert count(db, model) == left, model.__name__
    assert db.scalar(select(func.count()).select_from(AuthSession).join(User)) == count(
        db, AuthSession
    )  # no session without a user

    # Alice's session is gone and her link no longer goes anywhere; Bob's still works.
    assert client.get("/v1/me", headers=alice).status_code == 401
    assert client.get(link, headers=CLICK, follow_redirects=False).status_code == 404
    assert client.get(pixel, headers={"User-Agent": GMAIL_PROXY}).status_code == 200
    assert client.get(bob_link, headers=CLICK, follow_redirects=False).status_code == 302
    # What remains is a record that a deletion happened, with nothing personal in it.
    log = db.scalar(select(AuditLog).where(AuditLog.action == "account_deleted"))
    assert (log.workspace_id, log.actor_user_id) == (None, None)
    assert "alice" not in str(log.detail)


def test_account_routes_need_a_session(client):
    assert client.get("/v1/account").status_code == 401
    assert client.get("/v1/suppressions").status_code == 401
    assert client.post("/v1/account/gmail/disconnect").status_code == 401
    assert client.request("DELETE", "/v1/account", json={"confirm": "DELETE"}).status_code == 401


# --- Housekeeping ---------------------------------------------------------------------------


def age(db, message_id, **values):
    db.execute(update(Message).where(Message.id == message_id).values(**values))
    db.commit()


def test_sweep_finishes_interrupted_cleaning_and_gives_up_after_a_day(client, db, alice):
    now = datetime.now(UTC)
    fresh, _, _ = send(client, alice, db, "sweep-fresh-1")
    stuck, _, _ = send(client, alice, db, "sweep-stuck-1")
    halfway, _, _ = send(client, alice, db, "sweep-half-1")
    ancient, _, _ = send(client, alice, db, "sweep-old-1")
    done, _, _ = send(client, alice, db, "sweep-done-1")
    age(db, fresh, sent_copy_status="pending", sent_at=now - timedelta(seconds=30))
    age(db, stuck, sent_copy_status="pending", sent_at=now - timedelta(minutes=30))
    age(db, halfway, sent_copy_status="inserted", sent_at=now - timedelta(hours=3))
    age(db, ancient, sent_copy_status="pending", sent_at=now - timedelta(hours=30))
    age(db, done, sent_copy_status="cleaned", sent_at=now - timedelta(hours=3))

    attempted = []
    result = maintenance.sweep(db, clean=lambda session, message_id: attempted.append(message_id))

    assert result["cleaning_resumed"] == 2
    assert {str(m) for m in attempted} == {stuck, halfway}  # not the fresh, done or ancient one
    db.expire_all()
    old = db.get(Message, ancient)
    assert (old.sent_copy_status, old.sent_copy_detail) == ("failed", "gave up after retrying")


def test_sweep_keeps_going_when_one_cleaning_crashes(client, db, alice):
    now = datetime.now(UTC)
    for n in range(2):
        message_id, _, _ = send(client, alice, db, f"sweep-crash-{n}")
        age(db, message_id, sent_copy_status="pending", sent_at=now - timedelta(minutes=30))
    calls = []

    def flaky(session, message_id):
        calls.append(message_id)
        if len(calls) == 1:
            raise RuntimeError("Gmail exploded")

    assert maintenance.sweep(db, clean=flaky)["cleaning_resumed"] == 2
    assert len(calls) == 2


def test_sweep_removes_only_abandoned_drafts(client, db, alice):
    now = datetime.now(UTC)
    keep_recent = register(client, alice, "draft-recent-1").json()["message_id"]
    old_draft = register(client, alice, "draft-old-1").json()["message_id"]
    undone = register(client, alice, "draft-undone-1").json()["message_id"]
    fresh_undo = register(client, alice, "draft-undone-2").json()["message_id"]
    sent_id, _, _ = send(client, alice, db, "draft-sent-1")
    late, pixel, _ = send(client, alice, db, "draft-late-1")
    for message_id in (undone, fresh_undo):
        client.patch(
            f"/v1/tracked-messages/{message_id}/status", json={"status": "cancelled"}, headers=alice
        )
    client.get(pixel, headers={"User-Agent": GMAIL_PROXY})  # this one has recipient activity
    long_ago = now - timedelta(days=40)
    age(db, old_draft, created_at=long_ago)
    age(db, undone, created_at=long_ago, updated_at=now - timedelta(days=8))
    age(db, sent_id, created_at=long_ago)
    age(db, late, created_at=long_ago, status="prepared")

    assert maintenance.sweep(db, clean=lambda *_: None)["drafts_removed"] == 2
    db.expire_all()
    left = {str(m) for m in db.scalars(select(Message.id))}
    assert left == {keep_recent, fresh_undo, sent_id, late}
    assert count(db, RecipientBinding) == 4  # their recipients went with them


def test_only_one_sweep_runs_at_a_time(db):
    from app.core.db import engine

    with engine.connect() as other:
        other.execute(text("SELECT pg_advisory_lock(:key)"), {"key": maintenance._LOCK_KEY})
        try:
            assert maintenance.sweep(db) == {"skipped": 1}
        finally:
            other.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": maintenance._LOCK_KEY})
    assert "skipped" not in maintenance.sweep(db, clean=lambda *_: None)
