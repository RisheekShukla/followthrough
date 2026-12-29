"""Housekeeping that must not depend on a request being alive.

Three jobs, safe to run at any time and from several processes at once:

1. Finish Sent-copy cleaning that a restart interrupted (PRD 4.2). The cleaning itself is
   resumable; this only notices jobs nobody is working on any more.
2. Give up on cleaning jobs that are still unfinished after a day.
3. Remove draft records that never became a send, and cancelled ones, after a retention period.
"""

import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

from sqlalchemy import delete, select, text, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.models import AuditLog, EngagementEvent, Message, TrackedLink
from app.services import reputation
from app.services.sent_copy import clean_sent_copy

logger = logging.getLogger(__name__)

# Any constant works; it only has to be the same in every process.
_LOCK_KEY = 7_203_114_005
_BATCH = 50


def _resume_cleaning(db: Session, now: datetime, clean: Callable) -> int:
    settings = get_settings()
    # The request that saw the send retries for this long; before that, it is still at work.
    in_flight = timedelta(seconds=sum(settings.sent_copy_retry_delays) + 120)
    give_up = timedelta(hours=settings.sent_copy_give_up_hours)
    unfinished = Message.sent_copy_status.in_(("pending", "inserted", "not_found"))

    db.execute(
        update(Message)
        .where(unfinished, Message.sent_at < now - give_up)
        .values(sent_copy_status="failed", sent_copy_detail="gave up after retrying")
    )
    db.commit()

    ids = db.scalars(
        select(Message.id)
        .where(
            Message.status == "sent",
            unfinished,
            Message.sent_at < now - in_flight,
            Message.sent_at >= now - give_up,
        )
        .order_by(Message.sent_at)
        .limit(_BATCH)
    ).all()
    for message_id in ids:
        try:
            clean(db, message_id)
        except Exception:
            db.rollback()
            logger.exception("sweep: cleaning crashed for %s", message_id)
    return len(ids)


def _remove_stale_drafts(db: Session, now: datetime) -> int:
    settings = get_settings()
    no_events = ~select(EngagementEvent.id).where(EngagementEvent.message_id == Message.id).exists()
    # A prepared message may still be a real send the extension failed to observe; its first
    # open would mark it sent. Only after a long quiet period is it safe to call it abandoned.
    stale_prepared = (Message.status == "prepared") & (
        Message.created_at < now - timedelta(days=settings.prepared_retention_days)
    )
    stale_cancelled = (Message.status == "cancelled") & (
        Message.updated_at < now - timedelta(days=settings.cancelled_retention_days)
    )
    result = db.execute(delete(Message).where((stale_prepared | stale_cancelled) & no_events))
    db.commit()
    return result.rowcount


_last_recheck = 0.0


def _recheck_links(db: Session, now: datetime, force: bool = False) -> int:
    """Disable links in recently sent emails whose destination has since been flagged."""
    global _last_recheck
    settings = get_settings()
    if not reputation.enabled():
        return 0
    due = time.monotonic() - _last_recheck >= settings.link_recheck_interval_minutes * 60
    if not (force or due or _last_recheck == 0.0):
        return 0
    _last_recheck = time.monotonic()

    recent = now - timedelta(days=settings.link_recheck_days)
    destinations = db.scalars(
        select(TrackedLink.validated_destination)
        .join(Message, Message.id == TrackedLink.message_id)
        .where(TrackedLink.enabled, Message.created_at >= recent)
        .distinct()
    ).all()
    # Not in a hurry here, so the lookup gets a generous timeout.
    flagged = reputation.unsafe_urls(destinations, timeout=10)
    if not flagged:
        return 0
    rows = db.execute(
        select(TrackedLink, Message.workspace_id)
        .join(Message, Message.id == TrackedLink.message_id)
        .where(TrackedLink.enabled, TrackedLink.validated_destination.in_(flagged))
    ).all()
    for link, workspace_id in rows:
        link.enabled = False
        db.add(
            AuditLog(
                workspace_id=workspace_id,
                action="unsafe_link_disabled",
                detail={"host": urlsplit(link.validated_destination).hostname},
            )
        )
    db.commit()
    return len(rows)


def sweep(
    db: Session | None = None, clean: Callable = clean_sent_copy, recheck_links: bool = False
) -> dict[str, int]:
    """Run every job once. Returns counts; `{"skipped": 1}` if another process is sweeping."""
    own = db is None
    db = db or SessionLocal()
    try:
        if not db.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": _LOCK_KEY}):
            return {"skipped": 1}
        try:
            now = datetime.now(UTC)
            result = {
                "cleaning_resumed": _resume_cleaning(db, now, clean),
                "drafts_removed": _remove_stale_drafts(db, now),
                "links_disabled": _recheck_links(db, now, force=recheck_links),
            }
        finally:
            db.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": _LOCK_KEY})
            db.commit()
        if any(result.values()):
            logger.info("sweep: %s", result)
        return result
    finally:
        if own:
            db.close()
