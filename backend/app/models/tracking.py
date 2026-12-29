import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at, in_list, uuid_pk

MESSAGE_STATUSES = ("prepared", "sent", "cancelled", "expired")
STATUS_SOURCES = ("observed", "inferred")
# Progress of replacing the sender's Sent copy with one that has no tracking (PRD 4.2).
SENT_COPY_STATUSES = ("pending", "inserted", "cleaned", "not_found", "failed", "skipped")
EVENT_TYPES = ("open", "click", "reply", "bounce")
CLASSIFICATIONS = ("observed", "likely_automated", "uncertain")
EVENT_SOURCES = ("pixel", "redirect", "manual", "mailbox_sync")
OUTCOME_TYPES = ("pending_followup", "replied", "meeting_booked", "won", "lost")
OUTCOME_SOURCES = ("manual", "mailbox_sync")


def _workspace_fk() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))


def _message_fk() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), index=True)


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint("workspace_id", "idempotency_key"),
        CheckConstraint(in_list("status", MESSAGE_STATUSES), name="status"),
        CheckConstraint(
            f"status_source IS NULL OR {in_list('status_source', STATUS_SOURCES)}",
            name="status_source",
        ),
        CheckConstraint(
            f"sent_copy_status IS NULL OR {in_list('sent_copy_status', SENT_COPY_STATUSES)}",
            name="sent_copy_status",
        ),
        Index("ix_messages_workspace_id_created_at", "workspace_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = _workspace_fk()
    account_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("connected_accounts.id", ondelete="CASCADE"), index=True
    )
    idempotency_key: Mapped[str]
    request_fingerprint: Mapped[str]
    subject_or_label: Mapped[str | None]
    status: Mapped[str] = mapped_column(server_default="prepared")
    status_source: Mapped[str | None]
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    provider_message_id: Mapped[str | None]
    provider_thread_id: Mapped[str | None]
    sent_copy_status: Mapped[str | None]
    sent_copy_detail: Mapped[str | None]
    clean_copy_provider_id: Mapped[str | None]
    # Set by the extension while the sender has this message on screen (PRD 4.2).
    sender_viewing_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class RecipientBinding(Base):
    __tablename__ = "recipient_bindings"

    id: Mapped[uuid.UUID] = uuid_pk()
    message_id: Mapped[uuid.UUID] = _message_fk()
    opaque_token_hash: Mapped[str] = mapped_column(unique=True)
    recipient_address_encrypted: Mapped[bytes] = mapped_column(LargeBinary)
    recipient_address_hash: Mapped[str] = mapped_column(index=True)
    created_at: Mapped[datetime] = created_at()


class TrackedLink(Base):
    __tablename__ = "tracked_links"
    __table_args__ = (UniqueConstraint("message_id", "position"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    message_id: Mapped[uuid.UUID] = _message_fk()
    position: Mapped[int]
    token_hash: Mapped[str] = mapped_column(unique=True)
    validated_destination: Mapped[str]
    enabled: Mapped[bool] = mapped_column(server_default="true")
    created_at: Mapped[datetime] = created_at()


class EngagementEvent(Base):
    __tablename__ = "engagement_events"
    __table_args__ = (
        CheckConstraint(in_list("event_type", EVENT_TYPES), name="event_type"),
        CheckConstraint(in_list("classification", CLASSIFICATIONS), name="classification"),
        CheckConstraint(in_list("source", EVENT_SOURCES), name="source"),
        Index("ix_engagement_events_message_id_occurred", "message_id", "occurred_at_utc"),
        Index("ix_engagement_events_workspace_id_occurred", "workspace_id", "occurred_at_utc"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = _workspace_fk()
    message_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"))
    link_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tracked_links.id", ondelete="CASCADE")
    )
    event_type: Mapped[str]
    occurred_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    classification: Mapped[str]
    classification_reason: Mapped[str | None]
    coarse_region: Mapped[str | None]
    source: Mapped[str]


class Outcome(Base):
    __tablename__ = "outcomes"
    __table_args__ = (
        CheckConstraint(in_list("outcome_type", OUTCOME_TYPES), name="outcome_type"),
        CheckConstraint(in_list("source", OUTCOME_SOURCES), name="source"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = _workspace_fk()
    message_id: Mapped[uuid.UUID] = _message_fk()
    outcome_type: Mapped[str]
    source: Mapped[str] = mapped_column(server_default="manual")
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Reminder(Base):
    __tablename__ = "reminders"
    __table_args__ = (Index("ix_reminders_workspace_id_due_at", "workspace_id", "due_at"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = _workspace_fk()
    message_id: Mapped[uuid.UUID] = _message_fk()
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()


class Suppression(Base):
    """Do-not-track list: exactly one of address_hash or domain is set."""

    __tablename__ = "suppressions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "address_hash", name="uq_suppressions_address"),
        UniqueConstraint("workspace_id", "domain", name="uq_suppressions_domain"),
        CheckConstraint("(address_hash IS NULL) <> (domain IS NULL)", name="one_target"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = _workspace_fk()
    address_hash: Mapped[str | None]
    # Lets the owner read their own list back; matching uses the hash.
    address_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    domain: Mapped[str | None]
    created_at: Mapped[datetime] = created_at()
