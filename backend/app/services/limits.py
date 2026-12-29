"""Reasons the server declines to track a message (PRD 3, 5 and 6).

A refusal never blocks an email: the extension sends it untracked and tells the sender why.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_address, normalize_address
from app.models import Message, Subscription, Suppression, Usage, Workspace

ACCOUNT_DISABLED = "account_disabled"
RECIPIENT_NOT_TRACKED = "recipient_not_tracked"
MONTHLY_LIMIT = "monthly_limit"
HOURLY_LIMIT = "hourly_limit"

REFUSAL_MESSAGES = {
    ACCOUNT_DISABLED: "Tracking is switched off for this account. Contact support.",
    RECIPIENT_NOT_TRACKED: "This recipient is on your do-not-track list.",
    MONTHLY_LIMIT: "You have used all your tracked emails for this month.",
    HOURLY_LIMIT: "Too many tracked emails in the last hour. Try again later.",
}


@dataclass(frozen=True)
class UsageSummary:
    plan: str
    used: int
    limit: int
    period_start: datetime


def _month_start(now: datetime) -> datetime:
    return now.astimezone(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def monthly_limit(plan: str) -> int:
    settings = get_settings()
    return settings.pro_monthly_limit if plan == "pro" else settings.free_monthly_limit


def usage_summary(db: Session, workspace_id: uuid.UUID) -> UsageSummary:
    start = _month_start(datetime.now(UTC))
    plan = db.scalar(
        select(Subscription.plan).where(
            Subscription.workspace_id == workspace_id, Subscription.status == "active"
        )
    )
    plan = plan or "free"
    used = db.scalar(
        select(Usage.usage_count).where(
            Usage.workspace_id == workspace_id, Usage.period == start.date()
        )
    )
    return UsageSummary(plan=plan, used=used or 0, limit=monthly_limit(plan), period_start=start)


def is_suppressed(db: Session, workspace_id: uuid.UUID, address: str) -> bool:
    """True when the address, its domain or a parent domain is on the do-not-track list."""
    normalized = normalize_address(address)
    labels = normalized.rsplit("@", 1)[-1].split(".")
    # "mail.big.example.com" is covered by "big.example.com" and "example.com", but a bare
    # top-level label such as "com" is never a match.
    domains = [".".join(labels[i:]) for i in range(len(labels) - 1)]
    return (
        db.scalar(
            select(Suppression.id)
            .where(
                Suppression.workspace_id == workspace_id,
                or_(
                    Suppression.address_hash == hash_address(address),
                    Suppression.domain.in_(domains),
                ),
            )
            .limit(1)
        )
        is not None
    )


def tracking_refusal(db: Session, workspace_id: uuid.UUID, recipient: str) -> str | None:
    """Return the code of the first rule that forbids tracking this message, or None."""
    disabled = db.scalar(select(Workspace.tracking_disabled_at).where(Workspace.id == workspace_id))
    if disabled is not None:
        return ACCOUNT_DISABLED
    if is_suppressed(db, workspace_id, recipient):
        return RECIPIENT_NOT_TRACKED

    usage = usage_summary(db, workspace_id)
    if usage.used >= usage.limit:
        return MONTHLY_LIMIT
    last_hour = db.scalar(
        select(func.count())
        .select_from(Message)
        .where(
            Message.workspace_id == workspace_id,
            Message.status == "sent",
            Message.sent_at >= datetime.now(UTC) - timedelta(hours=1),
        )
    )
    if last_hour >= get_settings().hourly_send_limit:
        return HOURLY_LIMIT
    return None
