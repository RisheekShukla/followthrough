"""Turning stored events into the four dashboard states (PRD 4.1).

Only events classified `observed` count. `uncertain` and `likely_automated` events stay in the
timeline with their label but never move a message's state or a metric. That keeps Google's
automatic fetch right after a send, scanners and the sender's own views out of the numbers.
"""

from sqlalchemy import and_, case, exists, func, select
from sqlalchemy.sql import ColumnElement

from app.models import EngagementEvent, Message, Outcome, TrackedLink

FULL_SIGNAL = "full_signal"
ENGAGED_WITHOUT_OPEN = "engaged_without_open"
OPEN_ONLY = "open_only"
NO_SIGNAL = "no_signal"
STATES = (FULL_SIGNAL, ENGAGED_WITHOUT_OPEN, OPEN_ONLY, NO_SIGNAL)

# Outcomes that mean the recipient answered, whatever the pixel saw.
REPLY_OUTCOMES = ("replied", "meeting_booked", "won", "lost")
# Reason stored when the sender uses "That was me" on an event.
MARKED_BY_SENDER = "marked_by_sender"


def _counted(event_type: str) -> ColumnElement[int]:
    return (
        select(func.count())
        .where(
            EngagementEvent.message_id == Message.id,
            EngagementEvent.event_type == event_type,
            EngagementEvent.classification == "observed",
        )
        .correlate(Message)
        .scalar_subquery()
    )


open_count = _counted("open")
click_count = _counted("click")
reply_event_count = _counted("reply")

last_activity = (
    select(func.max(EngagementEvent.occurred_at_utc))
    .where(
        EngagementEvent.message_id == Message.id,
        EngagementEvent.classification == "observed",
    )
    .correlate(Message)
    .scalar_subquery()
)

# The newest outcome row is the current one; older rows are history.
current_outcome = (
    select(Outcome.outcome_type)
    .where(Outcome.message_id == Message.id)
    .order_by(Outcome.recorded_at.desc(), Outcome.id.desc())
    .limit(1)
    .correlate(Message)
    .scalar_subquery()
)

link_count = (
    select(func.count())
    .where(TrackedLink.message_id == Message.id)
    .correlate(Message)
    .scalar_subquery()
)

has_links = exists().where(TrackedLink.message_id == Message.id).correlate(Message)

_opened = open_count > 0
_engaged = (click_count > 0) | (reply_event_count > 0) | current_outcome.in_(REPLY_OUTCOMES)

state = case(
    (and_(_opened, _engaged), FULL_SIGNAL),
    (_engaged, ENGAGED_WITHOUT_OPEN),
    (_opened, OPEN_ONLY),
    else_=NO_SIGNAL,
)
