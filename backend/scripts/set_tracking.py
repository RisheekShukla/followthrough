"""Abuse off switch: turn all tracking off (or back on) for one account.

    docker compose run --rm backend python -m scripts.set_tracking --email a@b.com --off "reason"
    docker compose run --rm backend python -m scripts.set_tracking --email a@b.com --on

While off: nothing new is tracked for the account, its tracked links show a neutral page
instead of redirecting, and its pixels record nothing. Sending email is never affected.
"""

import argparse
import sys
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import AuditLog, User, Workspace, WorkspaceMember


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--email", required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--off", metavar="REASON")
    group.add_argument("--on", action="store_true")
    args = parser.parse_args()

    with SessionLocal() as db:
        workspaces = db.scalars(
            select(Workspace)
            .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
            .join(User, User.id == WorkspaceMember.user_id)
            .where(User.email == args.email.lower())
        ).all()
        if not workspaces:
            print(f"No account found for {args.email}")
            return 1
        for workspace in workspaces:
            workspace.tracking_disabled_at = None if args.on else datetime.now(UTC)
            workspace.tracking_disabled_reason = None if args.on else args.off
            db.add(
                AuditLog(
                    workspace_id=workspace.id,
                    action="tracking_enabled" if args.on else "tracking_disabled",
                    detail=None if args.on else {"reason": args.off},
                )
            )
        db.commit()
        print(
            f"Tracking {'on' if args.on else 'OFF'} for {args.email} ({len(workspaces)} workspace)"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
