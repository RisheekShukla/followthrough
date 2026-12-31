"""Watch the service and email the people who run it (see app/services/monitoring.py).

python -m scripts.monitor              keep watching, one look every MONITOR_INTERVAL_SECONDS
python -m scripts.monitor --once       one look, then stop
python -m scripts.monitor --test       send one sample of every alert, to check the mail setup
python -m scripts.monitor --preview D  write every sample alert as an HTML file into folder D
"""

import argparse
import logging
import time
from pathlib import Path

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.services import alerts
from app.services.monitoring import Monitor


def samples() -> list[alerts.Alert]:
    return [
        alerts.down("The API", "ConnectError"),
        alerts.recovered("The API", 7 * 60),
        alerts.crash(
            "KeyError", "api/v1/messages.py:214", "GET /v1/messages/{message_id}/timeline", 3
        ),
        alerts.backup_stale(31),
        alerts.disk_low(9, 3.4),
        alerts.tracking_switched_off(1),
        alerts.beta_signups(["p***@acme.com · Acme Corp · Sales lead", "s***@example.org"]),
        alerts.new_users(2),
        alerts.milestone(1000),
        alerts.digest(
            alerts.DayStats(
                emails=42,
                opens=31,
                clicks=12,
                filtered=57,
                new_users=3,
                beta_signups=5,
                backup_age_hours=6,
                disk_percent_free=71,
            )
        ),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--preview", metavar="FOLDER")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = get_settings()

    if args.preview:
        folder = Path(args.preview)
        folder.mkdir(parents=True, exist_ok=True)
        for alert in samples():
            subject, _, html = alerts.render(alert)
            page = f'<!doctype html><meta charset="utf-8"><title>{subject}</title>{html}'
            (folder / f"{alert.kind}.html").write_text(page, encoding="utf-8")
            print(f"{alert.kind}: {subject}")
        return

    if not alerts.enabled(settings):
        raise SystemExit("Alerts are off: set ALERT_EMAIL_TO and SMTP_HOST (see GO_LIVE.md).")

    if args.test:
        sent = [alerts.send(alert, settings) for alert in samples()]
        print(
            f"sent {sum(sent)} of {len(sent)} sample alerts "
            f"to {len(settings.alert_email_to)} address(es)"
        )
        raise SystemExit(0 if all(sent) else 1)

    monitor = Monitor(settings, SessionLocal)
    while True:
        try:
            monitor.tick()
        except Exception:
            logging.exception("monitor look failed")
        if args.once:
            return
        time.sleep(settings.monitor_interval_seconds)


if __name__ == "__main__":
    main()
