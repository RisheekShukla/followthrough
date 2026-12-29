import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import AuthContext, get_auth
from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import derive_token, encrypt_address, hash_address, hash_token
from app.models import (
    AuditLog,
    ConnectedAccount,
    EngagementEvent,
    Message,
    RecipientBinding,
    TrackedLink,
)
from app.services.classification import LIKELY_AUTOMATED, SENDER_VIEW
from app.services.limits import REFUSAL_MESSAGES, tracking_refusal
from app.services.links import link_rejection
from app.services.messages import mark_cancelled, mark_sent
from app.services.reputation import unsafe_urls
from app.services.sent_copy import run_with_retries

router = APIRouter(prefix="/v1/tracked-messages", tags=["tracked-messages"])

MAX_LINKS = 50


class LinkIn(BaseModel):
    url: str = Field(max_length=8192)
    # Visible anchor text, used only to decide eligibility; it is not stored.
    text: str | None = Field(default=None, max_length=2000)


class TrackedMessageIn(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=128)
    provider: Literal["gmail"] = "gmail"
    account_address: EmailStr
    recipient_address: EmailStr
    subject: str | None = Field(default=None, max_length=500)
    links: list[LinkIn] = Field(default_factory=list, max_length=MAX_LINKS)


class TrackedLinkOut(BaseModel):
    position: int
    url: str
    tracked_url: str


class SkippedLinkOut(BaseModel):
    position: int
    url: str
    reason: str


class TrackedMessageOut(BaseModel):
    message_id: uuid.UUID
    status: str
    pixel_url: str
    links: list[TrackedLinkOut]
    skipped_links: list[SkippedLinkOut]


class StatusIn(BaseModel):
    status: Literal["sent", "cancelled"]
    provider_message_id: str | None = Field(default=None, max_length=255)
    provider_thread_id: str | None = Field(default=None, max_length=255)


class SenderViewIn(BaseModel):
    tokens: list[str] = Field(min_length=1, max_length=50)


class StatusOut(BaseModel):
    message_id: uuid.UUID
    status: str
    status_source: str | None
    sent_at: datetime | None


def _fingerprint(body: TrackedMessageIn) -> str:
    payload = body.model_dump(mode="json", exclude={"idempotency_key"})
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _response(db: Session, message: Message, body: TrackedMessageIn) -> TrackedMessageOut:
    base = get_settings().public_base_url
    links = db.scalars(
        select(TrackedLink)
        .where(TrackedLink.message_id == message.id)
        .order_by(TrackedLink.position)
    ).all()
    # Anything in the request that did not become a tracked link was skipped: by the rules,
    # or because its destination was flagged as unsafe when the draft was registered.
    tracked = {link.position for link in links}
    skipped = [
        SkippedLinkOut(
            position=i,
            url=link.url,
            reason=link_rejection(link.url, link.text) or "unsafe_destination",
        )
        for i, link in enumerate(body.links)
        if i not in tracked
    ]
    return TrackedMessageOut(
        message_id=message.id,
        status=message.status,
        pixel_url=f"{base}/p/{derive_token(message.id, 'pixel')}.png",
        links=[
            TrackedLinkOut(
                position=link.position,
                url=link.validated_destination,
                tracked_url=f"{base}/r/{derive_token(message.id, f'link:{link.position}')}",
            )
            for link in links
        ],
        skipped_links=skipped,
    )


def _find(db: Session, workspace_id: uuid.UUID, key: str) -> Message | None:
    return db.scalar(
        select(Message).where(Message.workspace_id == workspace_id, Message.idempotency_key == key)
    )


def _replay(db: Session, existing: Message, body: TrackedMessageIn, fingerprint: str):
    if existing.request_fingerprint != fingerprint:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Idempotency key was already used with a different request"
        )
    return _response(db, existing, body)


@router.post("", response_model=TrackedMessageOut, status_code=status.HTTP_201_CREATED)
def register_message(
    body: TrackedMessageIn,
    response: Response,
    auth: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
):
    fingerprint = _fingerprint(body)
    existing = _find(db, auth.workspace_id, body.idempotency_key)
    if existing is not None:
        response.status_code = status.HTTP_200_OK
        return _replay(db, existing, body, fingerprint)

    # Checked only for a new registration: a draft already accepted keeps its answer.
    if refusal := tracking_refusal(db, auth.workspace_id, body.recipient_address):
        # 403 with a code the extension shows to the sender. The email itself is never blocked.
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            {"code": refusal, "message": REFUSAL_MESSAGES[refusal]},
        )

    account_address = body.account_address.lower()
    db.execute(
        insert(ConnectedAccount)
        .values(
            workspace_id=auth.workspace_id,
            provider=body.provider,
            external_account_id=account_address,
        )
        .on_conflict_do_nothing()
    )
    account_id = db.scalar(
        select(ConnectedAccount.id).where(
            ConnectedAccount.workspace_id == auth.workspace_id,
            ConnectedAccount.provider == body.provider,
            ConnectedAccount.external_account_id == account_address,
        )
    )

    message = Message(
        id=uuid.uuid4(),
        workspace_id=auth.workspace_id,
        account_id=account_id,
        idempotency_key=body.idempotency_key,
        request_fingerprint=fingerprint,
        subject_or_label=body.subject,
        status="prepared",
    )
    db.add(message)
    db.add(
        RecipientBinding(
            message_id=message.id,
            opaque_token_hash=hash_token(derive_token(message.id, "pixel")),
            recipient_address_encrypted=encrypt_address(body.recipient_address),
            recipient_address_hash=hash_address(body.recipient_address),
        )
    )
    eligible = [
        (position, link.url)
        for position, link in enumerate(body.links)
        if link_rejection(link.url, link.text) is None
    ]
    unsafe = unsafe_urls(url for _, url in eligible)
    for position, url in eligible:
        if url in unsafe:
            continue  # left exactly as the sender wrote it
        db.add(
            TrackedLink(
                message_id=message.id,
                position=position,
                token_hash=hash_token(derive_token(message.id, f"link:{position}")),
                validated_destination=url,
            )
        )
    if unsafe:
        # For abuse review: which account tried to track a flagged destination. Host only.
        hosts = sorted({urlsplit(url).hostname or "" for url in unsafe})
        db.add(
            AuditLog(
                workspace_id=auth.workspace_id,
                actor_user_id=auth.user.id,
                action="unsafe_link_not_tracked",
                detail={"hosts": hosts},
            )
        )
    try:
        db.commit()
    except IntegrityError:
        # A concurrent request with the same idempotency key won the race.
        db.rollback()
        existing = _find(db, auth.workspace_id, body.idempotency_key)
        if existing is None:
            raise
        response.status_code = status.HTTP_200_OK
        return _replay(db, existing, body, fingerprint)
    return _response(db, message, body)


@router.patch("/{message_id}/status", response_model=StatusOut)
def update_status(
    message_id: uuid.UUID,
    body: StatusIn,
    background: BackgroundTasks,
    auth: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
):
    """Status rules from PRD section 4.3. Quota is consumed on `sent`, returned on Undo Send."""
    message = db.scalar(
        select(Message)
        .where(Message.id == message_id, Message.workspace_id == auth.workspace_id)
        .with_for_update()
    )
    if message is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found")

    if message.status != body.status:
        if message.status == "prepared" and body.status == "sent":
            mark_sent(db, message, source="observed")
            if get_settings().sent_copy_cleaning_enabled:
                message.sent_copy_status = "pending"
                background.add_task(run_with_retries, message.id)
        elif message.status in ("prepared", "sent") and body.status == "cancelled":
            mark_cancelled(db, message)
        else:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"Cannot change status from {message.status} to {body.status}",
            )

    if body.status == "sent":
        message.provider_message_id = body.provider_message_id or message.provider_message_id
        message.provider_thread_id = body.provider_thread_id or message.provider_thread_id
    db.commit()
    return StatusOut(
        message_id=message.id,
        status=message.status,
        status_source=message.status_source,
        sent_at=message.sent_at,
    )


@router.post("/sender-view")
def sender_view(
    body: SenderViewIn,
    auth: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
):
    """The extension saw the sender looking at their own tracked message(s).

    The pixel request and this report race each other, so both orders are handled: opens that
    arrive in the next window are labelled as the sender's, and opens recorded in the window
    just before are relabelled.
    """
    now = datetime.now(UTC)
    window = timedelta(seconds=get_settings().sender_view_window_seconds)
    hashes = [hash_token(token) for token in body.tokens if len(token) <= 128]
    message_ids = db.scalars(
        select(Message.id)
        .join(RecipientBinding, RecipientBinding.message_id == Message.id)
        .where(
            Message.workspace_id == auth.workspace_id,
            RecipientBinding.opaque_token_hash.in_(hashes),
        )
    ).all()
    if message_ids:
        db.execute(
            update(Message)
            .where(Message.id.in_(message_ids))
            .values(sender_viewing_until=now + window)
        )
        db.execute(
            update(EngagementEvent)
            .where(
                EngagementEvent.message_id.in_(message_ids),
                EngagementEvent.event_type == "open",
                EngagementEvent.occurred_at_utc >= now - window,
            )
            .values(classification=LIKELY_AUTOMATED, classification_reason=SENDER_VIEW)
        )
        db.commit()
    return {"matched": len(message_ids)}
