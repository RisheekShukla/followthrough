"""Alert emails for whoever runs the service: problems, good news and a daily summary.

Each alert is written here as plain data (`Alert`) and turned into an email by `render`.
Sending never raises: a mail server that is down must not take the API or the monitor with it.
Alerts carry counts and names of parts of the system, never recipient addresses, message
subjects, tracking links or IP addresses.
"""

import logging
import random
import smtplib
import ssl
import threading
import time
from dataclasses import dataclass, field
from email.message import EmailMessage
from html import escape

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

# Header colours per tone: (background, text).
TONES = {
    "fire": ("#b42318", "#ffffff"),
    "warn": ("#ffc83d", "#3d2a00"),
    "good": ("#047857", "#ffffff"),
    "party": ("#6d28d9", "#ffffff"),
    "calm": ("#18181b", "#ffffff"),
}


@dataclass
class Alert:
    kind: str
    tone: str
    emoji: str
    subject: str
    headline: str
    lines: list[str] = field(default_factory=list)
    stats: list[tuple[str, str]] = field(default_factory=list)  # (big value, small label)
    todo: list[str] = field(default_factory=list)
    signoff: str = ""


def _pick(options: list[str]) -> str:
    return random.choice(options)


def _minutes(seconds: float) -> str:
    minutes = max(1, round(seconds / 60))
    if minutes < 60:
        return f"{minutes} min"
    hours, rest = divmod(minutes, 60)
    return f"{hours} h {rest} min" if rest else f"{hours} h"


def _plural(count: int, one: str, many: str | None = None) -> str:
    return f"{count} {one if count == 1 else (many or one + 's')}"


# --- Problems -------------------------------------------------------------------------------


def down(part: str, detail: str) -> Alert:
    return Alert(
        kind="down",
        tone="fire",
        emoji="🚨",
        subject=_pick(
            [
                f"MAYDAY: {part} has left the chat",
                f"{part} is down. Repeat: {part} is DOWN",
                f"Arre! {part} just fainted",
            ]
        ),
        headline=f"{part} is not answering",
        lines=[
            f"I knocked three times in a row. Nothing. Last thing I saw: {detail}.",
            "While this lasts, opens and clicks may not be recorded.",
        ],
        todo=[
            "docker compose -f docker-compose.prod.yml ps",
            "docker compose -f docker-compose.prod.yml logs --tail 100 api",
        ],
        signoff=_pick(["Drop the chai. This one is real.", "I'll keep knocking every minute."]),
    )


def recovered(part: str, seconds: float) -> Alert:
    return Alert(
        kind="recovered",
        tone="good",
        emoji="🫀",
        subject=_pick(
            [
                f"We're back, baby: {part} is alive",
                f"{part} woke up. Crisis over",
                f"False alarm retired: {part} is answering again",
            ]
        ),
        headline=f"{part} is back",
        lines=[f"It was away for about {_minutes(seconds)}. Now answering normally."],
        signoff=_pick(["You may resume your chai.", "Heart rate: back to normal."]),
    )


def crash(error_type: str, where: str, route: str, count: int) -> Alert:
    return Alert(
        kind="crash",
        tone="fire",
        emoji="💥",
        subject=_pick(
            [
                f"Something went boom: {error_type}",
                f"The API tripped over a {error_type}",
                f"Bug on the loose: {error_type}",
            ]
        ),
        headline="The API hit an error it did not expect",
        lines=[
            f"What: {error_type}",
            f"Where in the code: {where}",
            f"On the route: {route}",
            f"Seen {_plural(count, 'time')} since the last note about it."
            if count > 1
            else "First time I'm seeing this one.",
            "The person on the other end got a 'something went wrong' answer.",
        ],
        todo=["docker compose -f docker-compose.prod.yml logs --tail 200 api"],
        signoff="I'll stay quiet about this exact error for a while. Fix it before I shout again.",
    )


def backup_stale(hours: float | None) -> Alert:
    age = (
        "I can't find any backup at all"
        if hours is None
        else f"The newest one is {hours:.0f} hours old"
    )
    return Alert(
        kind="backup_stale",
        tone="warn",
        emoji="🧯",
        subject=_pick(
            [
                "No fresh backup. We are walking a tightrope without a net",
                "Backup went missing. Future-you is nervous",
            ]
        ),
        headline="The daily database backup is late",
        lines=[f"{age}. There should be a new one every 24 hours."],
        todo=["docker compose -f docker-compose.prod.yml logs --tail 50 backup"],
        signoff="Nothing is lost yet. It only matters on the day something breaks.",
    )


def disk_low(percent_free: float, free_gb: float) -> Alert:
    return Alert(
        kind="disk_low",
        tone="warn",
        emoji="🐘",
        subject=_pick(
            [
                f"The server is stuffed: only {percent_free:.0f}% disk left",
                f"Disk diet needed: {free_gb:.1f} GB free",
            ]
        ),
        headline="The server is running out of disk space",
        lines=[
            f"{free_gb:.1f} GB free, which is {percent_free:.0f}% of the disk.",
            "A full disk stops the database, and then everything else.",
        ],
        todo=["docker system df", "docker image prune"],
        signoff="Old images and old backups are the usual suspects.",
    )


def tracking_switched_off(count: int) -> Alert:
    return Alert(
        kind="tracking_off",
        tone="warn",
        emoji="🚧",
        subject=_pick(
            [
                "The bouncer threw someone out: tracking switched off",
                "Abuse control fired. Somebody got benched",
            ]
        ),
        headline=f"Tracking was switched off for {_plural(count, 'workspace')}",
        lines=[
            "The abuse controls did this on their own, usually because of a flagged link.",
            "Their emails still send. They are just not tracked.",
        ],
        todo=[
            "docker compose -f docker-compose.prod.yml exec api python -m scripts.set_tracking -h"
        ],
        signoff="Worth a look to confirm it was the right call.",
    )


# --- Good news ------------------------------------------------------------------------------


def beta_signups(people: list[str]) -> Alert:
    count = len(people)
    return Alert(
        kind="beta_signup",
        tone="party",
        emoji="🎉",
        subject=_pick(
            [
                f"Ding ding! {_plural(count, 'new person', 'new people')} want in",
                f"{_plural(count, 'fresh beta sign-up')} just landed",
                "Somebody out there believes in us",
            ]
        ),
        headline=f"{_plural(count, 'new beta sign-up')}",
        lines=people[:10] + ([f"…and {count - 10} more"] if count > 10 else []),
        todo=["docker compose -f docker-compose.prod.yml exec api python -m scripts.beta_signups"],
        signoff="Addresses are shortened here. The command above shows the full list.",
    )


def new_users(count: int) -> Alert:
    return Alert(
        kind="new_user",
        tone="party",
        emoji="🙌",
        subject=_pick(
            [
                f"{_plural(count, 'new human')} just signed in",
                f"Fresh blood: {_plural(count, 'new user')}",
            ]
        ),
        headline=f"{_plural(count, 'new user')} signed in for the first time",
        lines=["They got past Google sign-in and landed in the product."],
        signoff="Now let's see if they send something.",
    )


def milestone(total: int) -> Alert:
    return Alert(
        kind="milestone",
        tone="party",
        emoji="🚀",
        subject=_pick(
            [
                f"MILESTONE: {total:,} emails tracked",
                f"{total:,} emails and counting. Mithai time",
            ]
        ),
        headline=f"{total:,} tracked emails sent through Followthrough",
        stats=[(f"{total:,}", "tracked emails, all time")],
        signoff="Screenshot this one.",
    )


@dataclass
class DayStats:
    emails: int = 0
    opens: int = 0
    clicks: int = 0
    filtered: int = 0  # opens and clicks we did not count: robots, proxies, the sender
    new_users: int = 0
    beta_signups: int = 0
    incidents: int = 0
    backup_age_hours: float | None = None
    disk_percent_free: float | None = None


def digest(stats: DayStats) -> Alert:
    if stats.incidents:
        mood, emoji, tone = "A bumpy day, but we are standing", "🩹", "warn"
    elif stats.emails == 0:
        mood, emoji, tone = "Quiet day. Suspiciously quiet", "🦗", "calm"
    elif stats.opens + stats.clicks >= stats.emails:
        mood, emoji, tone = "People are READING. Good day", "🔥", "good"
    else:
        mood, emoji, tone = "Steady day at the office", "☕", "good"

    lines = []
    if stats.filtered:
        lines.append(
            f"I ignored {_plural(stats.filtered, 'open or click', 'opens and clicks')} "
            "that came from robots, mail servers or the sender."
        )
    if stats.new_users or stats.beta_signups:
        lines.append(
            f"Growth: {_plural(stats.new_users, 'new user')}, "
            f"{_plural(stats.beta_signups, 'beta sign-up')}."
        )
    if stats.incidents:
        lines.append(f"Outages I shouted about: {stats.incidents}.")
    if stats.backup_age_hours is not None:
        lines.append(f"Newest backup: {stats.backup_age_hours:.0f} hours old.")
    if stats.disk_percent_free is not None:
        lines.append(f"Disk: {stats.disk_percent_free:.0f}% free.")
    lines.append("If this email ever stops arriving, the monitor itself is down.")

    return Alert(
        kind="digest",
        tone=tone,
        emoji=emoji,
        subject=f"Yesterday at Followthrough: {mood.lower()}",
        headline=mood,
        stats=[
            (f"{stats.emails:,}", "emails tracked"),
            (f"{stats.opens:,}", "human opens"),
            (f"{stats.clicks:,}", "human clicks"),
        ],
        lines=lines,
        signoff=_pick(["Same time tomorrow.", "That's the day. Go get the next one."]),
    )


# --- Turning an alert into an email ---------------------------------------------------------


def render(alert: Alert) -> tuple[str, str, str]:
    """Subject, plain text and HTML for one alert."""
    subject = f"{alert.emoji} {alert.subject}"

    text = [alert.headline, ""]
    text += [f"{value}  {label}" for value, label in alert.stats]
    text += [""] * bool(alert.stats) + alert.lines
    if alert.todo:
        text += ["", "Try:"] + [f"  {command}" for command in alert.todo]
    if alert.signoff:
        text += ["", alert.signoff]

    back, front = TONES.get(alert.tone, TONES["calm"])
    font = "font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif"
    tiles = "".join(
        f'<td align="center" style="padding:14px 6px;background:#f4f4f5;border-radius:12px">'
        f'<div style="font-size:28px;font-weight:800;color:#18181b">{escape(value)}</div>'
        f'<div style="font-size:12px;color:#5f5f68">{escape(label)}</div></td>'
        for value, label in alert.stats
    )
    stats = (
        f'<table role="presentation" width="100%" cellspacing="8" cellpadding="0" '
        f'style="margin:0 0 8px"><tr>{tiles}</tr></table>'
        if tiles
        else ""
    )
    lines = "".join(
        f'<p style="margin:0 0 10px;font-size:15px;line-height:1.5;color:#27272a">'
        f"{escape(line)}</p>"
        for line in alert.lines
    )
    todo = (
        '<p style="margin:14px 0 6px;font-size:12px;font-weight:700;letter-spacing:.05em;'
        'text-transform:uppercase;color:#5f5f68">Try this</p>'
        + "".join(
            f'<pre style="margin:0 0 6px;padding:10px 12px;background:#18181b;color:#e4e4e7;'
            f'border-radius:10px;font-size:12px;white-space:pre-wrap;word-break:break-all">'
            f"{escape(command)}</pre>"
            for command in alert.todo
        )
        if alert.todo
        else ""
    )
    signoff = (
        f'<p style="margin:16px 0 0;font-size:13px;color:#5f5f68">'
        f"<em>{escape(alert.signoff)}</em></p>"
        if alert.signoff
        else ""
    )
    html = (
        f'<div style="margin:0;padding:24px 12px;background:#f4f4f5;{font}">'
        f'<table role="presentation" align="center" width="100%" cellspacing="0" cellpadding="0" '
        f'style="max-width:520px;margin:0 auto;background:#ffffff;border-radius:18px;'
        f'overflow:hidden">'
        f'<tr><td align="center" style="padding:28px 24px;background:{back};color:{front}">'
        f'<div style="font-size:52px;line-height:1">{alert.emoji}</div>'
        f'<div style="margin-top:10px;font-size:22px;line-height:1.25;font-weight:800">'
        f"{escape(alert.headline)}</div></td></tr>"
        f'<tr><td style="padding:22px 24px 24px">{stats}{lines}{todo}{signoff}</td></tr>'
        f"</table>"
        f'<p style="margin:14px 0 0;text-align:center;font-size:11px;color:#8a8a93">'
        f"Followthrough monitor · sent only to the people who run the service</p></div>"
    )
    return subject, "\n".join(text), html


def enabled(settings: Settings | None = None) -> bool:
    settings = settings or get_settings()
    return bool(settings.alert_email_to and settings.smtp_host)


def send(alert: Alert, settings: Settings | None = None) -> bool:
    """Email one alert. Returns whether it went out; never raises."""
    settings = settings or get_settings()
    if not enabled(settings):
        return False
    try:
        subject, text, html = render(alert)
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = settings.alert_email_from or settings.smtp_username or "alerts@localhost"
        message["To"] = ", ".join(settings.alert_email_to)
        message.set_content(text)
        message.add_alternative(html, subtype="html")

        context = ssl.create_default_context()
        if settings.smtp_port == 465:
            server = smtplib.SMTP_SSL(
                settings.smtp_host, settings.smtp_port, timeout=15, context=context
            )
        else:
            server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15)
        with server:
            if settings.smtp_port != 465 and settings.smtp_starttls:
                server.starttls(context=context)
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password or "")
            server.send_message(message)
        return True
    except Exception:
        logger.exception("could not send the %s alert", alert.kind)
        return False


def send_in_background(alert: Alert) -> None:
    threading.Thread(target=send, args=(alert,), daemon=True).start()


class Quiet:
    """Lets one alert per key through per `seconds`, and counts the ones it held back."""

    def __init__(self, seconds: float):
        self.seconds = seconds
        self._last: dict[str, float] = {}
        self._held: dict[str, int] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> int:
        """0 to stay quiet, otherwise how many times this happened since the last alert."""
        now = time.monotonic() if now is None else now
        with self._lock:
            last = self._last.get(key)
            if last is not None and now - last < self.seconds:
                self._held[key] = self._held.get(key, 0) + 1
                return 0
            self._last[key] = now
            return self._held.pop(key, 0) + 1
