import uuid
from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at, uuid_pk


class BetaSignup(Base):
    """Someone who asked to join the beta from the public website. Not a user yet."""

    __tablename__ = "beta_signups"

    id: Mapped[uuid.UUID] = uuid_pk()
    email: Mapped[str] = mapped_column(unique=True)
    company: Mapped[str | None]
    role: Mapped[str | None]
    created_at: Mapped[datetime] = created_at()
