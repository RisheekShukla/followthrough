import pytest
from sqlalchemy import select

from app.models import EngagementEvent
from app.services import geo
from app.services.classification import LIKELY_AUTOMATED, OBSERVED, UNCERTAIN
from tests.test_dashboard_api import CLICK, OPEN, send

MUMBAI = {"country": {"iso_code": "IN"}, "subdivisions": [{"names": {"en": "Maharashtra"}}]}
OUTLOOK = {"User-Agent": "Microsoft Office/16.0 (Windows NT 10.0; Microsoft Outlook 16.0.17328)"}


@pytest.fixture
def everywhere_is_mumbai(monkeypatch):
    """Any address resolves to Maharashtra, and the test client's address counts as public."""
    geo.set_lookup(lambda address: MUMBAI)
    monkeypatch.setattr(geo, "locate", lambda client_ip: "IN/Maharashtra" if client_ip else None)
    yield
    geo.set_lookup(None)


@pytest.fixture
def lookup():
    calls = []

    def fake(address):
        calls.append(address)
        return MUMBAI

    geo.set_lookup(fake)
    yield calls
    geo.set_lookup(None)


def test_locate_gives_country_and_region(lookup):
    assert geo.locate("8.8.8.8") == "IN/Maharashtra"
    assert geo.locate("::ffff:8.8.8.8") == "IN/Maharashtra"
    assert lookup == ["8.8.8.8", "8.8.8.8"]


def test_locate_refuses_private_and_malformed_addresses_without_a_lookup(lookup):
    for address in (None, "", "testclient", "10.0.0.4", "127.0.0.1", "192.168.1.9", "fe80::1"):
        assert geo.locate(address) is None
    assert lookup == []


def test_locate_copes_with_thin_or_broken_records():
    geo.set_lookup(lambda address: {"country": {"iso_code": "de"}})
    assert geo.locate("8.8.8.8") == "DE"
    geo.set_lookup(lambda address: {"country": {"iso_code": "US"}, "subdivisions": [{}]})
    assert geo.locate("8.8.8.8") == "US"
    for record in (None, {}, {"country": {"iso_code": "USA"}}, "nonsense"):
        geo.set_lookup(lambda address, record=record: record)
        assert geo.locate("8.8.8.8") is None

    def broken(address):
        raise RuntimeError("corrupt file")

    geo.set_lookup(broken)
    assert geo.locate("8.8.8.8") is None
    geo.set_lookup(None)


def test_no_location_file_means_no_location(monkeypatch, tmp_path):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "geoip_db_path", str(tmp_path / "missing.mmdb"))
    geo.set_lookup(None)
    assert geo.locate("8.8.8.8") is None
    geo.set_lookup(None)


def test_only_the_recipients_own_device_gets_a_location(lookup):
    assert geo.region_for("8.8.8.8", OBSERVED, "browser_navigation") == "IN/Maharashtra"
    assert geo.region_for("8.8.8.8", OBSERVED, "outlook_client") == "IN/Maharashtra"
    # Google's and Yahoo's servers fetched the image: that is their address, not the reader's.
    assert geo.region_for("8.8.8.8", OBSERVED, "gmail_image_proxy") is None
    assert geo.region_for("8.8.8.8", OBSERVED, "yahoo_image_proxy") is None
    # Scanners and automatic loads are not people.
    assert geo.region_for("8.8.8.8", UNCERTAIN, "cloud_network") is None
    assert geo.region_for("8.8.8.8", LIKELY_AUTOMATED, "automation_user_agent") is None


def test_click_is_located_and_gmail_open_is_marked_hidden(client, db, alice, everywhere_is_mumbai):
    sent = send(client, alice, db, "geo-click-and-open")
    client.get(sent["pixel"], headers=OPEN)
    client.get(sent["link"], headers=CLICK, follow_redirects=False)

    stored = {
        event.event_type: event.coarse_region for event in db.scalars(select(EngagementEvent))
    }
    assert stored == {"open": None, "click": "IN/Maharashtra"}

    body = client.get(f"/v1/messages/{sent['id']}/timeline", headers=alice).json()
    assert body["places"] == [{"country": "IN", "region": "Maharashtra", "opens": 0, "clicks": 1}]
    assert body["hidden_opens"] == 1
    by_type = {event["type"]: event for event in body["events"]}
    assert (by_type["click"]["country"], by_type["click"]["region"]) == ("IN", "Maharashtra")
    assert by_type["click"]["location_hidden"] is False
    assert (by_type["open"]["country"], by_type["open"]["location_hidden"]) == (None, True)


def test_overview_lists_places_for_the_period(client, db, alice, bob, everywhere_is_mumbai):
    first = send(client, alice, db, "geo-overview-one")
    second = send(client, alice, db, "geo-overview-two")
    client.get(first["link"], headers=CLICK, follow_redirects=False)
    client.get(second["link"], headers=CLICK, follow_redirects=False)
    client.get(second["pixel"], headers=OUTLOOK)
    client.get(second["pixel"], headers=OPEN)

    body = client.get("/v1/analytics/overview", headers=alice).json()
    assert body["places"] == [{"country": "IN", "region": "Maharashtra", "opens": 1, "clicks": 2}]
    assert body["hidden_opens"] == 1

    other = client.get("/v1/analytics/overview", headers=bob).json()  # another workspace
    assert (other["places"], other["hidden_opens"]) == ([], 0)


def test_an_event_the_sender_marks_as_their_own_leaves_the_places(
    client, db, alice, everywhere_is_mumbai
):
    sent = send(client, alice, db, "geo-marked-mine")
    client.get(sent["link"], headers=CLICK, follow_redirects=False)
    timeline = client.get(f"/v1/messages/{sent['id']}/timeline", headers=alice).json()
    event_id = timeline["events"][0]["id"]

    after = client.post(f"/v1/messages/{sent['id']}/events/{event_id}/mine", headers=alice).json()

    assert after["places"] == []
    assert after["events"][0]["country"] is None
