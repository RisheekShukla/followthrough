"""Dashboard routes: message list, timeline, overview numbers, outcomes, reminders.

Every query filters on the caller's workspace id. A message that belongs to another workspace
is reported as 404, the same as one that does not exist.
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.auth import AuthContext, get_auth
from app.core.db import get_db
from app.core.security import decrypt_address
from app.models import (
    EngagementEvent,
    Message,
    Outcome,
    RecipientBinding,
    Reminder,
    TrackedLink,
)
from app.services import engagement, geo
from app.services.classification import LIKELY_AUTOMATED

router = APIRouter(prefix="/v1", tags=["dashboard"])

State = Literal["full_signal", "engaged_without_open", "open_only", "no_signal"]
OutcomeType = Literal["pending_followup", "replied", "meeting_booked", "won", "lost"]


class ReminderOut(BaseModel):
    due_at: datetime
    completed_at: datetime | None


class MessageOut(BaseModel):
    id: uuid.UUID
    subject: str | None
    recipient: str | None
    sent_at: datetime
    send_inferred: bool
    state: State
    opens: int
    clicks: int
    links: int
    last_activity_at: datetime | None
    outcome: OutcomeType | None
    reminder: ReminderOut | None


class MessageListOut(BaseModel):
    items: list[MessageOut]
    total: int
    limit: int
    offset: int


class EventOut(BaseModel):
    id: uuid.UUID
    type: str
    occurred_at: datetime
    classification: str
    reason: str | None
    counted: bool
    link_url: str | None
    country: str | None  # two-letter code; set only when the recipient's own device was seen
    region: str | None
    location_hidden: bool  # counted, but it came through the mail provider's servers


class PlaceOut(BaseModel):
    """Counted activity from one place. Clicks, plus opens loaded by the recipient's device."""

    country: str
    region: str | None
    opens: int
    clicks: int


class TimelineOut(BaseModel):
    message: MessageOut
    events: list[EventOut]
    places: list[PlaceOut]
    hidden_opens: int  # counted opens whose location the mail provider hides


def _places(rows: list[tuple[str, str, int]], limit: int | None = None) -> list[PlaceOut]:
    """Turn (coarse_region, event_type, count) rows into places, busiest first."""
    found: dict[str, PlaceOut] = {}
    for coarse_region, event_type, count in rows:
        if coarse_region not in found:
            country, region = geo.split(coarse_region)
            found[coarse_region] = PlaceOut(country=country, region=region, opens=0, clicks=0)
        if event_type == "open":
            found[coarse_region].opens += count
        elif event_type == "click":
            found[coarse_region].clicks += count
    ordered = sorted(
        found.values(), key=lambda p: (-(p.opens + p.clicks), p.country, p.region or "")
    )
    return ordered[:limit] if limit else ordered


class OutcomeIn(BaseModel):
    outcome: OutcomeType | None


class ReminderIn(BaseModel):
    due_at: datetime | None = None
    completed: bool = False


def _reminders(db: Session, message_ids: list[uuid.UUID]) -> dict[uuid.UUID, ReminderOut]:
    if not message_ids:
        return {}
    rows = db.scalars(
        select(Reminder).where(Reminder.message_id.in_(message_ids)).order_by(Reminder.created_at)
    ).all()
    # One reminder per message is kept; if history ever leaves several, the newest wins.
    return {r.message_id: ReminderOut(due_at=r.due_at, completed_at=r.completed_at) for r in rows}


def _message_query(workspace_id: uuid.UUID):
    return (
        select(
            Message,
            RecipientBinding.recipient_address_encrypted,
            engagement.state.label("state"),
            engagement.open_count.label("opens"),
            engagement.click_count.label("clicks"),
            engagement.link_count.label("links"),
            engagement.last_activity.label("last_activity"),
            engagement.current_outcome.label("outcome"),
        )
        .outerjoin(RecipientBinding, RecipientBinding.message_id == Message.id)
        .where(Message.workspace_id == workspace_id, Message.status == "sent")
    )


def _to_out(row, reminders: dict[uuid.UUID, ReminderOut]) -> MessageOut:
    message, encrypted = row[0], row[1]
    return MessageOut(
        id=message.id,
        subject=message.subject_or_label,
        recipient=decrypt_address(encrypted) if encrypted else None,
        sent_at=message.sent_at,
        send_inferred=message.status_source == "inferred",
        state=row.state,
        opens=row.opens,
        clicks=row.clicks,
        links=row.links,
        last_activity_at=row.last_activity,
        outcome=row.outcome,
        reminder=reminders.get(message.id),
    )


def _owned_message(db: Session, auth: AuthContext, message_id: uuid.UUID) -> Message:
    message = db.scalar(
        select(Message).where(
            Message.id == message_id,
            Message.workspace_id == auth.workspace_id,
            Message.status == "sent",
        )
    )
    if message is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found")
    return message


def _one(db: Session, auth: AuthContext, message_id: uuid.UUID) -> MessageOut:
    row = db.execute(_message_query(auth.workspace_id).where(Message.id == message_id)).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found")
    return _to_out(row, _reminders(db, [message_id]))


@router.get("/messages", response_model=MessageListOut)
def list_messages(
    state: State | None = None,
    follow_up: bool = False,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
):
    """Sent tracked messages, newest first. `follow_up` keeps only those with an open reminder."""
    query = _message_query(auth.workspace_id)
    if state:
        query = query.where(engagement.state == state)
    if follow_up:
        query = query.where(
            select(Reminder.id)
            .where(Reminder.message_id == Message.id, Reminder.completed_at.is_(None))
            .exists()
        )
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(
        query.order_by(Message.sent_at.desc(), Message.id).limit(limit).offset(offset)
    ).all()
    reminders = _reminders(db, [row[0].id for row in rows])
    return MessageListOut(
        items=[_to_out(row, reminders) for row in rows], total=total, limit=limit, offset=offset
    )


@router.get("/messages/{message_id}/timeline", response_model=TimelineOut)
def timeline(
    message_id: uuid.UUID,
    auth: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
):
    message = _one(db, auth, message_id)
    rows = db.execute(
        select(EngagementEvent, TrackedLink.validated_destination)
        .outerjoin(TrackedLink, TrackedLink.id == EngagementEvent.link_id)
        .where(
            EngagementEvent.message_id == message_id,
            EngagementEvent.workspace_id == auth.workspace_id,
        )
        .order_by(EngagementEvent.occurred_at_utc, EngagementEvent.id)
    ).all()
    events = []
    located: list[tuple[str, str, int]] = []
    hidden_opens = 0
    for event, destination in rows:
        counted = event.classification == "observed"
        hidden = (
            counted
            and event.event_type == "open"
            and event.classification_reason in geo.HIDDEN_BY_PROVIDER
        )
        country = region = None
        if counted and event.coarse_region:
            country, region = geo.split(event.coarse_region)
            located.append((event.coarse_region, event.event_type, 1))
        hidden_opens += hidden
        events.append(
            EventOut(
                id=event.id,
                type=event.event_type,
                occurred_at=event.occurred_at_utc,
                classification=event.classification,
                reason=event.classification_reason,
                counted=counted,
                link_url=destination,
                country=country,
                region=region,
                location_hidden=hidden,
            )
        )
    return TimelineOut(
        message=message, events=events, places=_places(located), hidden_opens=hidden_opens
    )


@router.patch("/messages/{message_id}/outcome", response_model=MessageOut)
def set_outcome(
    message_id: uuid.UUID,
    body: OutcomeIn,
    auth: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
):
    """Record what came of a message by hand. `null` clears every manual outcome."""
    _owned_message(db, auth, message_id)
    if body.outcome is None:
        db.execute(
            delete(Outcome).where(Outcome.message_id == message_id, Outcome.source == "manual")
        )
    else:
        db.add(
            Outcome(
                workspace_id=auth.workspace_id,
                message_id=message_id,
                outcome_type=body.outcome,
                source="manual",
                recorded_at=datetime.now(UTC),
            )
        )
    db.commit()
    return _one(db, auth, message_id)


@router.put("/messages/{message_id}/reminder", response_model=MessageOut)
def set_reminder(
    message_id: uuid.UUID,
    body: ReminderIn,
    auth: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
):
    """Set, complete or remove the follow-up reminder. No notification is sent in the beta."""
    _owned_message(db, auth, message_id)
    existing = db.scalars(select(Reminder).where(Reminder.message_id == message_id)).all()
    now = datetime.now(UTC)
    if body.completed:
        if not existing:
            raise HTTPException(status.HTTP_409_CONFLICT, "No reminder to complete")
        for reminder in existing:
            reminder.completed_at = reminder.completed_at or now
    else:
        for reminder in existing:
            db.delete(reminder)
        if body.due_at is not None:
            db.add(
                Reminder(workspace_id=auth.workspace_id, message_id=message_id, due_at=body.due_at)
            )
    db.commit()
    return _one(db, auth, message_id)


@router.post("/messages/{message_id}/events/{event_id}/mine", response_model=TimelineOut)
def that_was_me(
    message_id: uuid.UUID,
    event_id: uuid.UUID,
    auth: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
):
    """ "That was me": the sender says an open or click was their own, so it stops counting."""
    _owned_message(db, auth, message_id)
    event = db.scalar(
        select(EngagementEvent).where(
            EngagementEvent.id == event_id,
            EngagementEvent.message_id == message_id,
            EngagementEvent.workspace_id == auth.workspace_id,
        )
    )
    if event is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Event not found")
    event.classification = LIKELY_AUTOMATED
    event.classification_reason = engagement.MARKED_BY_SENDER
    db.commit()
    return timeline(message_id, auth, db)


class Ratio(BaseModel):
    count: int
    out_of: int


class DayOut(BaseModel):
    """What became of the emails sent on one day (UTC). Days add up to the overview totals."""

    date: date
    sent: int
    opened: int
    clicked: int
    replied: int


class OverviewOut(BaseModel):
    days: int
    sent: int
    states: dict[State, int]
    opened: Ratio
    clicked: Ratio  # out of messages that had at least one tracked link
    replied: Ratio
    outcomes: dict[OutcomeType, int]
    follow_ups_due: int
    follow_ups_upcoming: int
    daily: list[DayOut]  # one entry per day of the period, oldest first, empty days included
    places: list[PlaceOut]  # where counted activity came from, busiest first (at most 8)
    hidden_opens: int


@router.get("/analytics/overview", response_model=OverviewOut)
def overview(
    days: int = Query(default=30, ge=1, le=365),
    auth: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
):
    """Counts for messages sent in the last `days` days, each with what it is counted out of."""
    now = datetime.now(UTC)
    since = now - timedelta(days=days)
    scope = (Message.workspace_id == auth.workspace_id) & (Message.status == "sent")
    rows = (
        select(
            func.date(func.timezone("UTC", Message.sent_at)).label("day"),
            engagement.state.label("state"),
            (engagement.open_count > 0).label("opened"),
            (engagement.click_count > 0).label("clicked"),
            engagement.has_links.label("has_links"),
            engagement.current_outcome.label("outcome"),
        )
        .where(scope, Message.sent_at >= since)
        .subquery()
    )
    totals = db.execute(
        select(
            func.count().label("sent"),
            func.count().filter(rows.c.opened).label("opened"),
            func.count().filter(rows.c.clicked).label("clicked"),
            func.count().filter(rows.c.has_links).label("with_links"),
            func.count().filter(rows.c.outcome.in_(engagement.REPLY_OUTCOMES)).label("replied"),
        )
    ).one()
    by_state = dict(db.execute(select(rows.c.state, func.count()).group_by(rows.c.state)).all())
    by_outcome = dict(
        db.execute(
            select(rows.c.outcome, func.count())
            .where(rows.c.outcome.is_not(None))
            .group_by(rows.c.outcome)
        ).all()
    )
    by_day = {
        row.day: row
        for row in db.execute(
            select(
                rows.c.day,
                func.count().label("sent"),
                func.count().filter(rows.c.opened).label("opened"),
                func.count().filter(rows.c.clicked).label("clicked"),
                func.count().filter(rows.c.outcome.in_(engagement.REPLY_OUTCOMES)).label("replied"),
            ).group_by(rows.c.day)
        )
    }
    daily = []
    day = since.date()
    while day <= now.date():
        row = by_day.get(day)
        daily.append(
            DayOut(
                date=day,
                sent=row.sent if row else 0,
                opened=row.opened if row else 0,
                clicked=row.clicked if row else 0,
                replied=row.replied if row else 0,
            )
        )
        day += timedelta(days=1)
    counted_events = (
        select(EngagementEvent)
        .join(Message, Message.id == EngagementEvent.message_id)
        .where(
            scope,
            Message.sent_at >= since,
            EngagementEvent.workspace_id == auth.workspace_id,
            EngagementEvent.classification == "observed",
        )
        .subquery()
    )
    located = db.execute(
        select(counted_events.c.coarse_region, counted_events.c.event_type, func.count())
        .where(counted_events.c.coarse_region.is_not(None))
        .group_by(counted_events.c.coarse_region, counted_events.c.event_type)
    ).all()
    hidden_opens = db.scalar(
        select(func.count())
        .select_from(counted_events)
        .where(
            counted_events.c.event_type == "open",
            counted_events.c.classification_reason.in_(geo.HIDDEN_BY_PROVIDER),
        )
    )
    open_reminders = (
        select(func.count())
        .select_from(Reminder)
        .join(Message, Message.id == Reminder.message_id)
        .where(scope, Reminder.workspace_id == auth.workspace_id, Reminder.completed_at.is_(None))
    )
    return OverviewOut(
        days=days,
        sent=totals.sent,
        states={name: by_state.get(name, 0) for name in engagement.STATES},
        opened=Ratio(count=totals.opened, out_of=totals.sent),
        clicked=Ratio(count=totals.clicked, out_of=totals.with_links),
        replied=Ratio(count=totals.replied, out_of=totals.sent),
        outcomes={name: by_outcome.get(name, 0) for name in OutcomeType.__args__},
        follow_ups_due=db.scalar(open_reminders.where(Reminder.due_at <= now)),
        follow_ups_upcoming=db.scalar(open_reminders.where(Reminder.due_at > now)),
        daily=daily,
        places=_places([tuple(row) for row in located], limit=8),
        hidden_opens=hidden_opens,
    )
