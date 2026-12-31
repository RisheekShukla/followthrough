import os
import smtplib
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import _error_quiet, app
from app.models import BetaSignup, Workspace
from app.services import alerts
from app.services.monitoring import Check, Monitor, mask, newest_backup_age_hours


def settings(tmp_path, **overrides) -> Settings:
    values = {
        "monitor_state_path": str(tmp_path / "state.json"),
        "monitor_disk_min_percent_free": 0,  # the real disk of the test machine is not under test
        "alert_email_to": ["ops@example.com"],
        "smtp_host": "smtp.example.com",
    }
    return Settings(**(values | overrides))


@pytest.fixture
def sent():
    return []


def monitor(tmp_path, db, sent, checks=None, **overrides) -> Monitor:
    @contextmanager
    def factory():
        yield db

    def send(alert):
        sent.append(alert)
        return True

    return Monitor(settings(tmp_path, **overrides), factory, send=send, checks=checks or [])


def kinds(sent):
    return [alert.kind for alert in sent]


NOW = datetime.now(UTC).replace(hour=1, minute=0)  # before the daily summary hour


def test_outage_alarms_once_after_three_failures_and_recovery_reports_how_long(tmp_path, db, sent):
    answers = iter([False, False, False, False, True, True])
    watcher = monitor(tmp_path, db, sent, [Check("The API", lambda: (next(answers), "HTTP 502"))])

    for minute in range(2):
        watcher.tick(NOW + timedelta(minutes=minute))
    assert sent == []  # one or two blips are not an outage

    watcher.tick(NOW + timedelta(minutes=2))
    watcher.tick(NOW + timedelta(minutes=3))
    assert kinds(sent) == ["down"]  # said once, not every minute

    watcher.tick(NOW + timedelta(minutes=4))
    watcher.tick(NOW + timedelta(minutes=5))
    assert kinds(sent) == ["down", "recovered"]
    assert "4 min" in sent[1].lines[0]  # counted from the first failure


def test_an_outage_in_progress_survives_a_monitor_restart(tmp_path, db, sent):
    failing = [Check("The API", lambda: (False, "ConnectError"))]
    first = monitor(tmp_path, db, sent, failing)
    for minute in range(3):
        first.tick(NOW + timedelta(minutes=minute))

    restarted = monitor(tmp_path, db, sent, [Check("The API", lambda: (True, "HTTP 200"))])
    restarted.tick(NOW + timedelta(minutes=10))
    assert kinds(sent) == ["down", "recovered"]


def test_a_probe_that_crashes_counts_as_a_failure(tmp_path, db, sent):
    def broken():
        raise RuntimeError("probe bug")

    watcher = monitor(tmp_path, db, sent, [Check("The database", broken)])
    for minute in range(3):
        watcher.tick(NOW + timedelta(minutes=minute))
    assert kinds(sent) == ["down"]


def test_first_look_announces_nothing_that_already_existed(tmp_path, db, sent, alice):
    db.add(BetaSignup(email="early@example.com"))
    db.flush()
    monitor(tmp_path, db, sent).tick(datetime.now(UTC).replace(hour=1) + timedelta(seconds=5))
    assert sent == []


def test_new_signups_and_users_are_announced_once_with_addresses_shortened(
    tmp_path, db, sent, client
):
    start = datetime.now(UTC) - timedelta(minutes=1)
    watcher = monitor(tmp_path, db, sent, monitor_digest_hour_utc=24)
    watcher.tick(start)

    db.add(BetaSignup(email="priya@acme.com", company="Acme Corp", role="Sales lead"))
    db.flush()
    client.post("/v1/auth/dev-login", json={"email": "newcomer@example.com"})

    later = datetime.now(UTC) + timedelta(minutes=1)
    watcher.tick(later)
    assert kinds(sent) == ["beta_signup", "new_user"]
    assert sent[0].lines == ["p***@acme.com · Acme Corp · Sales lead"]
    assert "priya" not in alerts.render(sent[0])[2]

    watcher.tick(later + timedelta(minutes=1))
    assert len(sent) == 2  # old news is not repeated


def test_tracking_switched_off_by_abuse_controls_is_reported(tmp_path, db, sent, alice):
    watcher = monitor(tmp_path, db, sent, monitor_digest_hour_utc=24)
    watcher.tick(datetime.now(UTC) - timedelta(minutes=1))
    sent.clear()

    workspace = db.query(Workspace).first()
    workspace.tracking_disabled_at = datetime.now(UTC)
    db.flush()
    watcher.tick(datetime.now(UTC) + timedelta(minutes=1))
    assert "tracking_off" in kinds(sent)


def test_late_or_missing_backup_is_reported_once_a_day(tmp_path, db, sent):
    backups = tmp_path / "backups"
    backups.mkdir()
    watcher = monitor(tmp_path, db, sent, monitor_backup_dir=str(backups))

    watcher.tick(NOW)
    watcher.tick(NOW + timedelta(minutes=1))
    assert kinds(sent) == ["backup_stale"]  # none at all, said once

    old = backups / "20260101-000000.dump"
    old.write_bytes(b"x")
    stale = (NOW - timedelta(hours=30)).timestamp()
    os.utime(old, (stale, stale))
    (backups / "half-written.dump.partial").write_bytes(b"x")  # not a finished backup
    assert round(newest_backup_age_hours(str(backups), NOW)) == 30

    watcher.tick(NOW + timedelta(hours=25))
    assert kinds(sent) == ["backup_stale", "backup_stale"]

    (backups / "fresh.dump").write_bytes(b"x")
    fresh = (NOW + timedelta(hours=49)).timestamp()
    os.utime(backups / "fresh.dump", (fresh, fresh))
    watcher.tick(NOW + timedelta(hours=50))
    assert len(sent) == 2


def test_low_disk_is_reported(tmp_path, db, sent):
    watcher = monitor(tmp_path, db, sent, monitor_disk_min_percent_free=101)
    watcher.tick(NOW)
    watcher.tick(NOW + timedelta(minutes=1))
    assert kinds(sent) == ["disk_low"]


def test_daily_summary_goes_out_once_after_the_set_hour_and_counts_outages(tmp_path, db, sent):
    day = datetime.now(UTC).replace(hour=1, minute=0)
    answers = iter([False, False, False, True, True, True, True])
    watcher = monitor(
        tmp_path,
        db,
        sent,
        [Check("The API", lambda: (next(answers), "x"))],
        monitor_digest_hour_utc=3,
    )
    watcher.tick(day.replace(hour=4))  # first day: nothing watched yet
    for minute in range(3):
        watcher.tick(day.replace(hour=5, minute=minute))
    watcher.tick(day.replace(hour=5, minute=10))
    assert kinds(sent) == ["down", "recovered"]

    tomorrow = day + timedelta(days=1)
    watcher.tick(tomorrow.replace(hour=2))
    assert "digest" not in kinds(sent)  # too early
    watcher.tick(tomorrow.replace(hour=3))
    watcher.tick(tomorrow.replace(hour=4))
    assert kinds(sent).count("digest") == 1
    summary = sent[-1]
    assert "Outages I shouted about: 1." in summary.lines
    assert [label for _, label in summary.stats] == [
        "emails tracked",
        "human opens",
        "human clicks",
    ]


def test_every_alert_renders_and_escapes_what_it_is_given():
    from scripts.monitor import samples

    for alert in samples():
        subject, text, html = alerts.render(alert)
        assert subject and alert.headline in text and "<table" in html
    _, _, html = alerts.render(alerts.beta_signups(["<script>alert(1)</script>"]))
    assert "<script>" not in html


def test_addresses_are_shortened():
    assert mask("priya@acme.com") == "p***@acme.com"
    assert mask("not-an-address") == "***"


def test_sending_is_off_without_settings_and_never_raises(tmp_path, monkeypatch):
    assert alerts.send(alerts.new_users(1), settings(tmp_path, smtp_host=None)) is False

    def refuse(*args, **kwargs):
        raise OSError("mail server unreachable")

    monkeypatch.setattr(smtplib, "SMTP", refuse)
    assert alerts.send(alerts.new_users(1), settings(tmp_path)) is False


def test_email_is_sent_with_login_and_both_text_and_html(tmp_path, monkeypatch):
    seen = {}

    class FakeServer:
        def __init__(self, host, port, timeout):
            seen["server"] = (host, port)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self, context):
            seen["tls"] = True

        def login(self, username, password):
            seen["login"] = username

        def send_message(self, message):
            seen["message"] = message

    monkeypatch.setattr(smtplib, "SMTP", FakeServer)
    config = settings(tmp_path, smtp_username="mailer", smtp_password="secret-value")
    assert alerts.send(alerts.milestone(1000), config) is True
    message = seen["message"]
    assert (seen["server"], seen["tls"], seen["login"]) == (
        ("smtp.example.com", 587),
        True,
        "mailer",
    )
    assert message["To"] == "ops@example.com" and "1,000" in message["Subject"]
    assert [part.get_content_type() for part in message.iter_parts()] == ["text/plain", "text/html"]
    assert "secret-value" not in message.as_string()


def test_quiet_lets_one_through_and_counts_the_rest():
    quiet = alerts.Quiet(60)
    assert quiet.allow("a", now=0) == 1
    assert quiet.allow("a", now=10) == 0
    assert quiet.allow("a", now=20) == 0
    assert quiet.allow("b", now=20) == 1
    assert quiet.allow("a", now=61) == 3


def test_unexpected_api_error_is_reported_once_without_personal_details(db, monkeypatch):
    def boom(secret: str):
        raise KeyError("recipient@example.org")

    app.add_api_route("/__boom/{secret}", boom)
    reported = []
    monkeypatch.setattr(alerts, "enabled", lambda *args: True)
    monkeypatch.setattr(alerts, "send_in_background", reported.append)
    _error_quiet._last.clear()
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            assert client.get("/__boom/tracking-token-123?x=1").status_code == 500
            assert client.get("/__boom/tracking-token-456").status_code == 500
    finally:
        app.router.routes[:] = [
            r for r in app.router.routes if getattr(r, "path", "") != "/__boom/{secret}"
        ]
        _error_quiet._last.clear()

    assert len(reported) == 1  # the repeat stays quiet
    _, text, html = alerts.render(reported[0])
    assert (
        "KeyError" in text and "GET /__boom/{secret}" in text and "test_monitoring.py" not in text
    )
    for private in ("tracking-token", "recipient@example.org", "x=1"):
        assert private not in text and private not in html
