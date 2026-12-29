"""Public "Join the beta" form. No sign-in; so it is small, strict and rate-limited."""

import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import BetaSignup

router = APIRouter(prefix="/v1", tags=["beta"])

MAX_PER_WINDOW = 5
WINDOW_SECONDS = 600
# Per-process and in memory: enough to stop one address flooding the table. The address is
# used only for this count and is never stored.
_recent: dict[str, deque[float]] = defaultdict(deque)


class BetaSignupIn(BaseModel):
    email: EmailStr
    company: str | None = Field(default=None, max_length=120)
    role: str | None = Field(default=None, max_length=80)
    # Hidden from people; a form-filling bot fills every field it finds.
    website: str | None = Field(default=None, max_length=200)

    @field_validator("company", "role")
    @classmethod
    def _tidy(cls, value: str | None) -> str | None:
        value = " ".join((value or "").split())
        return value or None


def _allowed(client: str) -> bool:
    now = time.monotonic()
    hits = _recent[client]
    while hits and now - hits[0] > WINDOW_SECONDS:
        hits.popleft()
    if len(hits) >= MAX_PER_WINDOW:
        return False
    hits.append(now)
    if len(_recent) > 10_000:
        _recent.clear()
    return True


@router.post("/beta-signups", status_code=status.HTTP_202_ACCEPTED)
def join_beta(body: BetaSignupIn, request: Request, db: Session = Depends(get_db)):
    """Always answers the same way, so the form cannot be used to test who has signed up."""
    client = request.client.host if request.client else "unknown"
    if not _allowed(client):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Try later.")
    if not body.website:
        db.execute(
            insert(BetaSignup)
            .values(email=body.email.lower(), company=body.company, role=body.role)
            .on_conflict_do_nothing(index_elements=["email"])
        )
        db.commit()
    return {"ok": True}
