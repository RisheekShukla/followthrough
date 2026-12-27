import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, in_list, uuid_pk

PLANS = ("free", "pro")
SUBSCRIPTION_STATUSES = ("active", "inactive")


class Subscription(Base):
    """P0: a manually set plan flag. Payment integration arrives in P1."""

    __tablename__ = "subscriptions"
    __table_args__ = (
        CheckConstraint(in_list("plan", PLANS), name="plan"),
        CheckConstraint(in_list("status", SUBSCRIPTION_STATUSES), name="status"),
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True
    )
    plan: Mapped[str] = mapped_column(server_default="free")
    status: Mapped[str] = mapped_column(server_default="active")
    billing_region: Mapped[str | None]
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Usage(Base):
    """Tracked sends per workspace per calendar month (period = first day of month, UTC)."""

    __tablename__ = "usage"
    __table_args__ = (
        UniqueConstraint("workspace_id", "period"),
        CheckConstraint("usage_count >= 0", name="usage_count_nonnegative"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    period: Mapped[date]
    usage_count: Mapped[int] = mapped_column(server_default="0")
