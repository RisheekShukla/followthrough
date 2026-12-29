import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, LargeBinary, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at, in_list, uuid_pk

ROLES = ("owner", "member")
PROVIDERS = ("gmail", "outlook")
ACCOUNT_STATES = ("active", "disconnected")
SESSION_KINDS = ("web", "extension")


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = uuid_pk()
    auth_subject: Mapped[str] = mapped_column(unique=True)
    email: Mapped[str]
    timezone: Mapped[str] = mapped_column(server_default="UTC")
    locale: Mapped[str] = mapped_column(server_default="en-IN")
    created_at: Mapped[datetime] = created_at()


class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str]
    # Abuse off switch (PRD 5). While set, nothing new is tracked for this workspace, its
    # tracked links stop redirecting and its pixels record nothing.
    tracking_disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    tracking_disabled_reason: Mapped[str | None]
    created_at: Mapped[datetime] = created_at()


class WorkspaceMember(Base):
    __tablename__ = "workspace_members"
    __table_args__ = (
        UniqueConstraint("workspace_id", "user_id"),
        CheckConstraint(in_list("role", ROLES), name="role"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str]
    created_at: Mapped[datetime] = created_at()


class ConnectedAccount(Base):
    __tablename__ = "connected_accounts"
    __table_args__ = (
        UniqueConstraint("workspace_id", "provider", "external_account_id"),
        CheckConstraint(in_list("provider", PROVIDERS), name="provider"),
        CheckConstraint(in_list("state", ACCOUNT_STATES), name="state"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    provider: Mapped[str]
    external_account_id: Mapped[str]
    state: Mapped[str] = mapped_column(server_default="active")
    # Gmail API access for Sent-copy cleaning (PRD 4.2). Null until the user connects Gmail.
    refresh_token_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    granted_scopes: Mapped[str | None]
    token_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()


class AuthSession(Base):
    """Server-side login session. Only the hash of the session token is stored."""

    __tablename__ = "sessions"
    __table_args__ = (CheckConstraint(in_list("kind", SESSION_KINDS), name="kind"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(unique=True)
    kind: Mapped[str] = mapped_column(server_default="web")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="SET NULL"), index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    action: Mapped[str]
    detail: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = created_at()
