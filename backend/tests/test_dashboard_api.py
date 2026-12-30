from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update

from app.core.auth import issue_login_code
from app.models import EngagementEvent, Message

CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36"
)
GMAIL_PROXY = (
    "Mozilla/5.0 (Windows NT 5.1; rv:11.0) Gecko Firefox/11.0 (via ggpht.com GoogleImageProxy)"
)
OPEN = {"User-Agent": GMAIL_PROXY}
CLICK = {
    "User-Agent": CHROME,
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-User": "?1",
}
SCANNER = {"User-Agent": "python-requests/2.32"}
DESTINATION = "https://example.org/deck?id=1"


def send(client, headers, db, key, *, link=True, recipient="recipient@example.org", sent=True):
    """Register a message and (by default) mark it sent an hour ago. Returns id, pixel, link."""
    body = client.post(
        "/v1/tracked-messages",
        headers=headers,
        json={
            "idempotency_key": key,
            "account_address": "sender@example.com",
            "recipient_address": recipient,
            "subject": f"Subject {key}",
            "links": [{"url": DESTINATION, "text": "our deck"}] if link else [],
        },
    ).json()
    message_id = body["message_id"]
    if sent:
        client.patch(
            f"/v1/tracked-messages/{message_id}/status", json={"status": "sent"}, headers=headers
        )
        db.execute(
            update(Message)
            .where(Message.id == message_id)
            .values(sent_at=datetime.now(UTC) - timedelta(hours=1))
        )
        db.commit()
    strip = "http://localhost:8000"
    return {
        "id": message_id,
        "pixel": body["pixel_url"].removeprefix(strip),
        "link": body["links"][0]["tracked_url"].removeprefix(strip) if link else None,
    }


def listed(client, headers, **params):
    response = client.get("/v1/messages", headers=headers, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def state_of(client, headers, message_id):
    return client.get(f"/v1/messages/{message_id}/timeline", headers=headers).json()["message"][
        "state"
    ]


# --- States ---------------------------------------------------------------------------------


def test_each_of_the_four_states(client, db, alice):
    nothing = send(client, alice, db, "state-none")
    opened = send(client, alice, db, "state-open")
    clicked = send(client, alice, db, "state-click")
    both = send(client, alice, db, "state-both")

    client.get(opened["pixel"], headers=OPEN)
    client.get(clicked["link"], headers=CLICK, follow_redirects=False)
    client.get(both["pixel"], headers=OPEN)
    client.get(both["link"], headers=CLICK, follow_redirects=False)

    assert state_of(client, alice, nothing["id"]) == "no_signal"
    assert state_of(client, alice, opened["id"]) == "open_only"
    assert state_of(client, alice, clicked["id"]) == "engaged_without_open"
    assert state_of(client, alice, both["id"]) == "full_signal"


def test_automated_and_uncertain_events_never_change_the_state(client, db, alice):
    message = send(client, alice, db, "state-noise")
    client.get(message["pixel"], headers=SCANNER)  # likely_automated
    client.get(message["link"], headers=SCANNER, follow_redirects=False)  # likely_automated
    client.get(message["pixel"], headers={"User-Agent": "SomeMailApp/3.1"})  # uncertain

    body = client.get(f"/v1/messages/{message['id']}/timeline", headers=alice).json()
    assert body["message"]["state"] == "no_signal"
    assert (body["message"]["opens"], body["message"]["clicks"]) == (0, 0)
    assert body["message"]["last_activity_at"] is None
    # ...but they are all still shown, labelled and marked as not counted.
    assert [(e["type"], e["classification"], e["counted"]) for e in body["events"]] == [
        ("open", "likely_automated", False),
        ("click", "likely_automated", False),
        ("open", "uncertain", False),
    ]


def test_a_manual_reply_counts_as_engagement_without_an_open(client, db, alice):
    message = send(client, alice, db, "state-reply", link=False)
    url = f"/v1/messages/{message['id']}/outcome"

    assert client.patch(url, json={"outcome": "replied"}, headers=alice).json()["state"] == (
        "engaged_without_open"
    )
    # A reminder-style outcome is not a reply.
    body = client.patch(url, json={"outcome": "pending_followup"}, headers=alice).json()
    assert (body["state"], body["outcome"]) == ("no_signal", "pending_followup")
    # Clearing removes it.
    body = client.patch(url, json={"outcome": None}, headers=alice).json()
    assert (body["state"], body["outcome"]) == ("no_signal", None)
    assert client.patch(url, json={"outcome": "nonsense"}, headers=alice).status_code == 422


# --- List -----------------------------------------------------------------------------------


def test_list_shows_sent_messages_only_newest_first_with_recipient(client, db, alice):
    first = send(client, alice, db, "list-first", recipient="one@example.org")
    second = send(client, alice, db, "list-second", recipient="two@example.org")
    send(client, alice, db, "list-draft", sent=False)  # still prepared: not listed
    undone = send(client, alice, db, "list-undone")
    client.patch(
        f"/v1/tracked-messages/{undone['id']}/status", json={"status": "cancelled"}, headers=alice
    )
    db.execute(
        update(Message)
        .where(Message.id == second["id"])
        .values(sent_at=datetime.now(UTC) - timedelta(minutes=5))
    )
    db.commit()
    client.get(first["pixel"], headers=OPEN)

    body = listed(client, alice)
    assert body["total"] == 2
    assert [m["id"] for m in body["items"]] == [second["id"], first["id"]]
    newest, oldest = body["items"]
    assert (newest["recipient"], newest["subject"]) == ("two@example.org", "Subject list-second")
    assert (oldest["opens"], oldest["links"], oldest["state"]) == (1, 1, "open_only")
    assert oldest["last_activity_at"] is not None


def test_list_filters_by_state_and_pages(client, db, alice):
    opened = send(client, alice, db, "filter-open")
    for n in range(3):
        send(client, alice, db, f"filter-quiet-{n}")
    client.get(opened["pixel"], headers=OPEN)

    body = listed(client, alice, state="open_only")
    assert (body["total"], [m["id"] for m in body["items"]]) == (1, [opened["id"]])
    assert listed(client, alice, state="no_signal")["total"] == 3

    page = listed(client, alice, limit=2, offset=2)
    assert (page["total"], len(page["items"])) == (4, 2)
    assert client.get("/v1/messages", headers=alice, params={"state": "bad"}).status_code == 422
    assert client.get("/v1/messages", headers=alice, params={"limit": 500}).status_code == 422


# --- Reminders ------------------------------------------------------------------------------


def test_reminder_can_be_set_moved_completed_and_removed(client, db, alice):
    message = send(client, alice, db, "reminder-1")
    url = f"/v1/messages/{message['id']}/reminder"
    tomorrow = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    yesterday = (datetime.now(UTC) - timedelta(days=1)).isoformat()

    assert client.put(url, json={"completed": True}, headers=alice).status_code == 409
    assert (
        client.put(url, json={"due_at": tomorrow}, headers=alice).json()["reminder"]["completed_at"]
        is None
    )
    assert listed(client, alice, follow_up=True)["total"] == 1
    assert client.get("/v1/analytics/overview", headers=alice).json()["follow_ups_upcoming"] == 1

    client.put(url, json={"due_at": yesterday}, headers=alice)  # moving replaces, not adds
    numbers = client.get("/v1/analytics/overview", headers=alice).json()
    assert (numbers["follow_ups_due"], numbers["follow_ups_upcoming"]) == (1, 0)

    done = client.put(url, json={"completed": True}, headers=alice).json()
    assert done["reminder"]["completed_at"] is not None
    assert listed(client, alice, follow_up=True)["total"] == 0

    assert client.put(url, json={"due_at": None}, headers=alice).json()["reminder"] is None


# --- That was me ----------------------------------------------------------------------------


def test_that_was_me_stops_an_open_from_counting(client, db, alice):
    message = send(client, alice, db, "that-was-me-1")
    client.get(message["pixel"], headers=OPEN)
    before = client.get(f"/v1/messages/{message['id']}/timeline", headers=alice).json()
    assert before["message"]["state"] == "open_only"
    event_id = before["events"][0]["id"]

    after = client.post(
        f"/v1/messages/{message['id']}/events/{event_id}/mine", headers=alice
    ).json()
    assert after["message"]["state"] == "no_signal"
    assert after["message"]["opens"] == 0
    assert (after["events"][0]["classification"], after["events"][0]["reason"]) == (
        "likely_automated",
        "marked_by_sender",
    )
    assert after["events"][0]["counted"] is False


# --- Overview -------------------------------------------------------------------------------


def test_overview_counts_with_what_they_are_out_of(client, db, alice):
    both = send(client, alice, db, "overview-both")
    opened = send(client, alice, db, "overview-open", link=False)
    send(client, alice, db, "overview-quiet", link=False)
    old = send(client, alice, db, "overview-old")
    send(client, alice, db, "overview-draft", sent=False)
    client.get(both["pixel"], headers=OPEN)
    client.get(both["pixel"], headers=OPEN)  # a second open is still one opened message
    client.get(both["link"], headers=CLICK, follow_redirects=False)
    client.get(opened["pixel"], headers=OPEN)
    client.patch(f"/v1/messages/{opened['id']}/outcome", json={"outcome": "won"}, headers=alice)
    db.execute(
        update(Message)
        .where(Message.id == old["id"])
        .values(sent_at=datetime.now(UTC) - timedelta(days=45))
    )
    db.commit()

    body = client.get("/v1/analytics/overview", headers=alice).json()
    assert body["days"] == 30
    assert body["sent"] == 3  # the 45-day-old one and the draft are outside
    assert body["opened"] == {"count": 2, "out_of": 3}
    assert body["clicked"] == {"count": 1, "out_of": 1}  # only one message had a link
    assert body["replied"] == {"count": 1, "out_of": 3}
    assert body["states"] == {
        "full_signal": 2,
        "engaged_without_open": 0,
        "open_only": 0,
        "no_signal": 1,
    }
    assert body["outcomes"]["won"] == 1
    assert (
        client.get("/v1/analytics/overview", headers=alice, params={"days": 90}).json()["sent"] == 4
    )


def test_overview_daily_series_covers_every_day_and_adds_up_to_the_totals(client, db, alice):
    both = send(client, alice, db, "daily-both")
    send(client, alice, db, "daily-quiet", link=False)
    client.get(both["pixel"], headers=OPEN)
    client.get(both["link"], headers=CLICK, follow_redirects=False)

    body = client.get("/v1/analytics/overview?days=7", headers=alice).json()
    daily = body["daily"]

    assert len(daily) == 8  # the period can touch eight calendar days
    assert [day["date"] for day in daily] == sorted(day["date"] for day in daily)
    assert daily[-1]["date"] == datetime.now(UTC).date().isoformat()
    for key, total in (
        ("sent", body["sent"]),
        ("opened", body["opened"]["count"]),
        ("clicked", body["clicked"]["count"]),
        ("replied", body["replied"]["count"]),
    ):
        assert sum(day[key] for day in daily) == total
    busy = [day for day in daily if day["sent"]]  # sent an hour ago: one day, usually today
    assert [(day["sent"], day["opened"], day["clicked"]) for day in busy] == [(2, 1, 1)]


def test_overview_is_all_zero_for_a_new_account(client, alice):
    body = client.get("/v1/analytics/overview", headers=alice).json()
    assert body["sent"] == 0
    assert body["opened"] == {"count": 0, "out_of": 0}
    assert set(body["states"].values()) == {0}


# --- Tenant isolation -----------------------------------------------------------------------


def test_another_workspace_sees_and_changes_nothing(client, db, alice, bob):
    message = send(client, alice, db, "tenant-1")
    client.get(message["pixel"], headers=OPEN)
    event_id = db.scalar(select(EngagementEvent.id))
    base = f"/v1/messages/{message['id']}"
    tomorrow = (datetime.now(UTC) + timedelta(days=1)).isoformat()

    assert listed(client, bob)["total"] == 0
    assert client.get("/v1/analytics/overview", headers=bob).json()["sent"] == 0
    assert client.get(f"{base}/timeline", headers=bob).status_code == 404
    assert client.patch(f"{base}/outcome", json={"outcome": "won"}, headers=bob).status_code == 404
    assert client.put(f"{base}/reminder", json={"due_at": tomorrow}, headers=bob).status_code == 404
    assert client.post(f"{base}/events/{event_id}/mine", headers=bob).status_code == 404

    # Nothing of Alice's moved.
    mine = client.get(f"{base}/timeline", headers=alice).json()
    assert (mine["message"]["state"], mine["message"]["outcome"]) == ("open_only", None)
    assert mine["message"]["reminder"] is None
    assert mine["events"][0]["classification"] == "observed"


def test_dashboard_routes_need_a_session(client):
    missing = "00000000-0000-0000-0000-000000000000"
    assert client.get("/v1/messages").status_code == 401
    assert client.get("/v1/analytics/overview").status_code == 401
    assert client.get(f"/v1/messages/{missing}/timeline").status_code == 401


def test_event_of_another_message_cannot_be_marked(client, db, alice):
    first = send(client, alice, db, "cross-message-1")
    second = send(client, alice, db, "cross-message-2")
    client.get(first["pixel"], headers=OPEN)
    event_id = db.scalar(select(EngagementEvent.id))
    response = client.post(f"/v1/messages/{second['id']}/events/{event_id}/mine", headers=alice)
    assert response.status_code == 404


# --- Dashboard sign-in ----------------------------------------------------------------------


def test_dashboard_code_is_exchanged_once_and_not_by_the_extension(client, db, alice):
    code = issue_login_code(db, "dev:alice@example.com", "web")
    # A dashboard code is useless at the extension's endpoint, and as a session token.
    assert client.post("/v1/auth/extension/token", json={"code": code}).status_code == 400
    assert client.get("/v1/me", headers={"Authorization": f"Bearer {code}"}).status_code == 401

    first = client.post("/v1/auth/web/token", json={"code": code})
    assert first.status_code == 200
    headers = {"Authorization": f"Bearer {first.json()['token']}"}
    assert client.get("/v1/me", headers=headers).json()["email"] == "alice@example.com"
    assert client.post("/v1/auth/web/token", json={"code": code}).status_code == 400
