"""Message status changes shared by the management API and the public tracking routes."""

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Message, Usage


def bump_usage(db: Session, workspace_id: uuid.UUID, period: date, delta: int) -> None:
    if delta > 0:
        stmt = insert(Usage).values(workspace_id=workspace_id, period=period, usage_count=delta)
        db.execute(
            stmt.on_conflict_do_update(
                index_elements=["workspace_id", "period"],
                set_={"usage_count": Usage.usage_count + delta},
            )
        )
    else:
        db.execute(
            update(Usage)
            .where(
                Usage.workspace_id == workspace_id,
                Usage.period == period,
                Usage.usage_count >= -delta,
            )
            .values(usage_count=Usage.usage_count + delta)
        )


def _period(moment: datetime) -> date:
    return moment.astimezone(UTC).date().replace(day=1)


def mark_sent(db: Session, message: Message, source: str) -> None:
    """prepared -> sent. Quota is consumed here, not when the draft is prepared."""
    message.status = "sent"
    message.status_source = source
    message.sent_at = datetime.now(UTC)
    bump_usage(db, message.workspace_id, _period(message.sent_at), 1)


def mark_cancelled(db: Session, message: Message) -> None:
    """Undo Send or a discarded draft. A send that was counted is returned to the quota."""
    if message.status == "sent" and message.sent_at is not None:
        bump_usage(db, message.workspace_id, _period(message.sent_at), -1)
    message.status = "cancelled"
