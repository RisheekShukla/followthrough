"""Public capture routes: the open pixel and the link redirect.

Guardrails (PRD section 2):
- The pixel always answers with the same PNG, whatever happens behind it.
- The redirect only ever sends people to a destination stored at registration time. Nothing in
  the request can influence where it goes.
- A failure to record an event never blocks the recipient.
"""

import base64
import logging
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import hash_token
from app.models import EngagementEvent, Message, RecipientBinding, TrackedLink, Workspace
from app.services import geo
from app.services.classification import (
    LIKELY_AUTOMATED,
    SENDER_VIEW,
    RequestSignals,
    classify_click,
    classify_open,
)
from app.services.links import destination_rejection
from app.services.messages import mark_sent

logger = logging.getLogger(__name__)
router = APIRouter(tags=["public-tracking"])

PIXEL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)
NO_STORE = {
    "Cache-Control": "no-store, no-cache, must-revalidate, private, max-age=0",
    "Pragma": "no-cache",
    "Expires": "0",
}
MAX_TOKEN_LENGTH = 128

_UNAVAILABLE_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="robots" content="noindex">
<title>Link unavailable</title></head>
<body style="font-family:system-ui,sans-serif;max-width:32rem;margin:15vh auto;padding:0 1rem">
<h1 style="font-size:1.25rem">This link is not available</h1>
<p>It may have been disabled or mistyped. Please ask the sender for the original link.</p>
</body></html>"""


def _pixel_response() -> Response:
    return Response(content=PIXEL, media_type="image/png", headers=NO_STORE)


def _unavailable(status_code: int) -> HTMLResponse:
    headers = {**NO_STORE, "X-Robots-Tag": "noindex"}
    return HTMLResponse(_UNAVAILABLE_PAGE, status_code=status_code, headers=headers)


def _signals(request: Request, message: Message, now: datetime) -> RequestSignals:
    headers = request.headers
    since = None
    if message.status == "sent" and message.status_source == "observed" and message.sent_at:
        since = (now - message.sent_at).total_seconds()
    return RequestSignals(
        user_agent=headers.get("user-agent", ""),
        client_ip=request.client.host if request.client else None,
        sec_fetch_mode=headers.get("sec-fetch-mode"),
        sec_fetch_dest=headers.get("sec-fetch-dest"),
        sec_fetch_user=headers.get("sec-fetch-user"),
        purpose=headers.get("sec-purpose") or headers.get("purpose") or headers.get("x-moz"),
        seconds_since_sent=since,
    )


def _tracking_disabled(db: Session, message: Message) -> bool:
    return (
        db.scalar(
            select(Workspace.tracking_disabled_at).where(Workspace.id == message.workspace_id)
        )
        is not None
    )


def _accepts_events(db: Session, message: Message, now: datetime) -> bool:
    """Apply the status rules of PRD section 4.3 to an incoming recipient event.

    Events on a freshly prepared message are ignored: they are the sender's own compose or
    Sent view, not the recipient. Once a prepared message is older than the threshold, an
    event is taken as evidence that it was sent without us observing it.
    """
    if message.status == "sent":
        return True
    if message.status != "prepared":
        return False  # cancelled or expired
    threshold = timedelta(seconds=get_settings().infer_sent_after_seconds)
    if now - message.created_at < threshold:
        return False
    mark_sent(db, message, source="inferred")
    return True


def _record(
    db: Session,
    message: Message,
    event_type: str,
    source: str,
    classification: tuple[str, str],
    now: datetime,
    link: TrackedLink | None = None,
    client_ip: str | None = None,
) -> None:
    label, reason = classification
    db.add(
        EngagementEvent(
            workspace_id=message.workspace_id,
            message_id=message.id,
            link_id=link.id if link else None,
            event_type=event_type,
            occurred_at_utc=now,
            classification=label,
            classification_reason=reason,
            coarse_region=geo.region_for(client_ip, label, reason),
            source=source,
        )
    )


@router.get("/p/{token:path}", include_in_schema=False)
def open_pixel(token: str, request: Request, db: Session = Depends(get_db)):
    # Matches everything under /p/ so that malformed paths get the same PNG as valid ones.
    token = token.removesuffix(".png")
    try:
        if len(token) <= MAX_TOKEN_LENGTH:
            message = db.scalar(
                select(Message)
                .join(RecipientBinding, RecipientBinding.message_id == Message.id)
                .where(RecipientBinding.opaque_token_hash == hash_token(token))
                .with_for_update(of=Message)
            )
            now = datetime.now(UTC)
            if (
                message is not None
                and not _tracking_disabled(db, message)
                and _accepts_events(db, message, now)
            ):
                signals = _signals(request, message, now)
                if message.sender_viewing_until and message.sender_viewing_until > now:
                    label = (LIKELY_AUTOMATED, SENDER_VIEW)
                else:
                    label = classify_open(signals)
                _record(db, message, "open", "pixel", label, now, client_ip=signals.client_ip)
            db.commit()
    except Exception:
        logger.exception("open pixel: failed to record event")
        try:
            db.rollback()
        except Exception:
            logger.exception("open pixel: rollback failed")
    return _pixel_response()


@router.api_route("/r/{token:path}", methods=["GET", "HEAD"], include_in_schema=False)
def link_redirect(token: str, request: Request, db: Session = Depends(get_db)):
    if len(token) > MAX_TOKEN_LENGTH:
        return _unavailable(404)
    try:
        row = db.execute(
            select(TrackedLink, Message, Workspace.tracking_disabled_at)
            .join(Message, Message.id == TrackedLink.message_id)
            .join(Workspace, Workspace.id == Message.workspace_id)
            .where(TrackedLink.token_hash == hash_token(token))
        ).first()
    except Exception:
        logger.exception("redirect: lookup failed")
        try:
            db.rollback()
        except Exception:
            logger.exception("redirect: rollback failed")
        return _unavailable(503)

    if row is None:
        return _unavailable(404)
    link, message, switched_off = row
    destination = link.validated_destination
    # Abuse controls (PRD 5): a disabled link, a switched-off account or a destination that has
    # since been blocked all end at the same neutral page, and nothing is recorded.
    if not link.enabled or switched_off or destination_rejection(destination):
        return _unavailable(410)

    # HEAD requests come from scanners and link checkers; resolve them without recording.
    if request.method == "GET":
        try:
            locked = db.scalar(
                select(Message)
                .where(Message.id == message.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            now = datetime.now(UTC)
            if locked is not None and _accepts_events(db, locked, now):
                signals = _signals(request, locked, now)
                _record(
                    db,
                    locked,
                    "click",
                    "redirect",
                    classify_click(signals),
                    now,
                    link,
                    client_ip=signals.client_ip,
                )
            db.commit()
        except Exception:
            logger.exception("redirect: failed to record event")
            try:
                db.rollback()
            except Exception:
                logger.exception("redirect: rollback failed")

    headers = {**NO_STORE, "Referrer-Policy": "no-referrer"}
    return RedirectResponse(destination, status_code=302, headers=headers)
