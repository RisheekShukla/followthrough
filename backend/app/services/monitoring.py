"""What the monitor watches, one look at a time. `scripts/monitor.py` calls `Monitor.tick` in a
loop; everything it needs to remember between looks lives in a small JSON file, so a restart
neither repeats old news nor forgets an outage in progress.
"""

import json
import logging
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import BetaSignup, EngagementEvent, Message, User, Workspace
from app.services import alerts
from app.services.alerts import Alert

logger = logging.getLogger(__name__)

FAILURES_BEFORE_ALARM = 3
MILESTONES = (1, 10, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 25000, 50000, 100000)
ONCE_A_DAY = timedelta(hours=24)


def _parse(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def mask(email: str) -> str:
    """`priya@acme.com` becomes `p***@acme.com`: enough to recognise, not enough to leak."""
    name, _, domain = email.partition("@")
    return f"{name[:1]}***@{domain}" if domain else "***"


def http_ok(url: str) -> tuple[bool, str]:
    try:
        response = httpx.get(url, timeout=5, follow_redirects=True)
    except httpx.HTTPError as error:
        return False, type(error).__name__
    return response.status_code < 500, f"HTTP {response.status_code}"


def newest_backup_age_hours(directory: str, now: datetime) -> float | None:
    """Age of the newest finished backup, or None when there is none."""
    files = list(Path(directory).glob("*.dump"))
    if not files:
        return None
    newest = max(file.stat().st_mtime for file in files)
    return max(0.0, (now.timestamp() - newest) / 3600)


def disk_free(path: str) -> tuple[float, float]:
    """(percent free, GB free)."""
    usage = shutil.disk_usage(path)
    return usage.free / usage.total * 100, usage.free / 1024**3


def day_stats(db: Session, since: datetime, until: datetime) -> alerts.DayStats:
    def events(event_type: str, counted: bool) -> int:
        observed = EngagementEvent.classification == "observed"
        return db.scalar(
            select(func.count())
            .select_from(EngagementEvent)
            .where(
                EngagementEvent.event_type == event_type,
                EngagementEvent.occurred_at_utc >= since,
                EngagementEvent.occurred_at_utc < until,
                observed if counted else ~observed,
            )
        )

    def created(model) -> int:
        return db.scalar(
            select(func.count())
            .select_from(model)
            .where(model.created_at >= since, model.created_at < until)
        )

    return alerts.DayStats(
        emails=db.scalar(
            select(func.count())
            .select_from(Message)
            .where(Message.status == "sent", Message.sent_at >= since, Message.sent_at < until)
        ),
        opens=events("open", True),
        clicks=events("click", True),
        filtered=events("open", False) + events("click", False),
        new_users=created(User),
        beta_signups=created(BetaSignup),
    )


@dataclass
class Check:
    name: str
    probe: Callable[[], tuple[bool, str]]


class Monitor:
    def __init__(
        self,
        settings: Settings,
        session_factory: Callable[[], Session],
        send: Callable[[Alert], bool] = alerts.send,
        checks: list[Check] | None = None,
    ):
        self.settings = settings
        self.session_factory = session_factory
        self.send = send
        self.checks = checks if checks is not None else self._default_checks()
        self.state = self._load()

    # --- state ------------------------------------------------------------------------------

    def _load(self) -> dict:
        try:
            return json.loads(Path(self.settings.monitor_state_path).read_text())
        except (OSError, ValueError):
            return {}

    def _save(self) -> None:
        path = Path(self.settings.monitor_state_path)
        try:
            partial = path.with_suffix(".partial")
            partial.write_text(json.dumps(self.state))
            partial.replace(path)
        except OSError:
            logger.exception("could not save the monitor state")

    def _due(self, key: str, now: datetime, every: timedelta = ONCE_A_DAY) -> bool:
        last = _parse(self.state.get(key))
        if last is not None and now - last < every:
            return False
        self.state[key] = now.isoformat()
        return True

    # --- checks -----------------------------------------------------------------------------

    def _default_checks(self) -> list[Check]:
        def database() -> tuple[bool, str]:
            try:
                with self.session_factory() as db:
                    db.execute(text("SELECT 1"))
                return True, "answered"
            except Exception as error:
                return False, type(error).__name__

        checks = [
            Check("The API", lambda: http_ok(self.settings.monitor_api_url)),
            Check("The database", database),
        ]
        if self.settings.monitor_dashboard_url:
            url = self.settings.monitor_dashboard_url
            checks.append(Check("The dashboard", lambda: http_ok(url)))
        return checks

    def _watch(self, check: Check, now: datetime) -> None:
        """Alarm after a few failures in a row, and say so once when it comes back."""
        try:
            ok, detail = check.probe()
        except Exception as error:  # a broken probe is a failed check, not a dead monitor
            ok, detail = False, type(error).__name__
        health = self.state.setdefault("health", {}).setdefault(check.name, {"fails": 0})
        if ok:
            if health.get("down_since"):
                away = (now - _parse(health["down_since"])).total_seconds()
                self.send(alerts.recovered(check.name, away))
            health.update(fails=0, down_since=None)
            return
        health["fails"] = health.get("fails", 0) + 1
        health.setdefault("first_fail", now.isoformat())
        if health["fails"] == 1:
            health["first_fail"] = now.isoformat()
        if health["fails"] >= FAILURES_BEFORE_ALARM and not health.get("down_since"):
            health["down_since"] = health["first_fail"]
            self.state["incidents"] = self.state.get("incidents", 0) + 1
            self.send(alerts.down(check.name, detail))

    def _housekeeping(self, now: datetime) -> tuple[float | None, float | None]:
        backup_age = None
        if self.settings.monitor_backup_dir:
            backup_age = newest_backup_age_hours(self.settings.monitor_backup_dir, now)
            late = backup_age is None or backup_age > self.settings.monitor_backup_max_age_hours
            if late and self._due("backup_alerted", now):
                self.send(alerts.backup_stale(backup_age))
        percent_free = None
        try:
            percent_free, free_gb = disk_free(self.settings.monitor_disk_path)
        except OSError:
            logger.exception("could not read disk space")
        else:
            low = percent_free < self.settings.monitor_disk_min_percent_free
            if low and self._due("disk_alerted", now):
                self.send(alerts.disk_low(percent_free, free_gb))
        return backup_age, percent_free

    # --- news and the daily summary ------------------------------------------------------------

    def _news(self, db: Session, now: datetime) -> None:
        since = _parse(self.state.get("news_since"))
        self.state["news_since"] = now.isoformat()
        total = db.scalar(select(func.count()).select_from(Message).where(Message.status == "sent"))
        reached = max((step for step in MILESTONES if step <= total), default=0)
        if since is None:
            # First run: start from here instead of announcing everything that already exists.
            self.state["milestone"] = reached
            return

        signups = db.execute(
            select(BetaSignup.email, BetaSignup.company, BetaSignup.role)
            .where(BetaSignup.created_at >= since, BetaSignup.created_at < now)
            .order_by(BetaSignup.created_at)
        ).all()
        if signups:
            people = [
                " · ".join(part for part in (mask(email), company, role) if part)
                for email, company, role in signups
            ]
            self.send(alerts.beta_signups(people))

        users = db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.created_at >= since, User.created_at < now)
        )
        if users:
            self.send(alerts.new_users(users))

        switched_off = db.scalar(
            select(func.count())
            .select_from(Workspace)
            .where(Workspace.tracking_disabled_at >= since, Workspace.tracking_disabled_at < now)
        )
        if switched_off:
            self.send(alerts.tracking_switched_off(switched_off))

        if reached > self.state.get("milestone", 0):
            self.state["milestone"] = reached
            self.send(alerts.milestone(reached))

    def _digest(self, db: Session, now: datetime, backup_age, percent_free) -> None:
        today = now.date().isoformat()
        if (
            now.hour < self.settings.monitor_digest_hour_utc
            or self.state.get("digest_day") == today
        ):
            return
        first_run = "digest_day" not in self.state
        self.state["digest_day"] = today
        if first_run:
            return  # nothing watched yet to summarise; the first summary comes tomorrow
        stats = day_stats(db, now - ONCE_A_DAY, now)
        stats.incidents = self.state.pop("incidents", 0)
        stats.backup_age_hours = backup_age
        stats.disk_percent_free = percent_free
        self.send(alerts.digest(stats))

    def tick(self, now: datetime | None = None) -> None:
        now = now or datetime.now(UTC)
        for check in self.checks:
            self._watch(check, now)
        backup_age, percent_free = self._housekeeping(now)
        try:
            with self.session_factory() as db:
                self._news(db, now)
                self._digest(db, now, backup_age, percent_free)
        except Exception:
            # The database check above already raises the alarm when it is the database.
            logger.exception("could not read news for the monitor")
        self._save()
