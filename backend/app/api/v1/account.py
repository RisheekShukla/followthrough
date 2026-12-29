"""Account settings: usage, the do-not-track list, disconnecting Gmail and deleting the account."""

import re
import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import SESSION_COOKIE, AuthContext, get_auth
from app.core.db import get_db
from app.core.security import decrypt_address, encrypt_address, hash_address, normalize_address
from app.models import AuditLog, ConnectedAccount, Suppression, User, Workspace, WorkspaceMember
from app.services import gmail
from app.services.limits import usage_summary

router = APIRouter(prefix="/v1", tags=["account"])

MAX_SUPPRESSIONS = 500
_ADDRESS = re.compile(r"^[^@\s]{1,64}@([a-z0-9-]+\.)+[a-z]{2,}$")
_DOMAIN = re.compile(r"^([a-z0-9-]+\.)+[a-z]{2,}$")


class UsageOut(BaseModel):
    used: int
    limit: int
    period_start: datetime


class GmailOut(BaseModel):
    address: str
    connected: bool


class AccountOut(BaseModel):
    email: str
    plan: str
    usage: UsageOut
    tracking_disabled: bool
    gmail: list[GmailOut]


class SuppressionOut(BaseModel):
    id: uuid.UUID
    kind: Literal["address", "domain"]
    value: str
    created_at: datetime


class SuppressionIn(BaseModel):
    value: str = Field(min_length=3, max_length=320)


class DeleteIn(BaseModel):
    # Typed by the user in the dashboard, so a stray request cannot wipe an account.
    confirm: Literal["DELETE"]


def _gmail_accounts(db: Session, workspace_id: uuid.UUID) -> list[ConnectedAccount]:
    return list(
        db.scalars(
            select(ConnectedAccount)
            .where(
                ConnectedAccount.workspace_id == workspace_id, ConnectedAccount.provider == "gmail"
            )
            .order_by(ConnectedAccount.created_at)
        )
    )


@router.get("/account", response_model=AccountOut)
def account(auth: AuthContext = Depends(get_auth), db: Session = Depends(get_db)):
    usage = usage_summary(db, auth.workspace_id)
    workspace = db.get(Workspace, auth.workspace_id)
    return AccountOut(
        email=auth.user.email,
        plan=usage.plan,
        usage=UsageOut(used=usage.used, limit=usage.limit, period_start=usage.period_start),
        tracking_disabled=workspace.tracking_disabled_at is not None,
        gmail=[
            GmailOut(
                address=row.external_account_id,
                connected=row.state == "active" and row.refresh_token_encrypted is not None,
            )
            for row in _gmail_accounts(db, auth.workspace_id)
        ],
    )


# --- Do-not-track list ----------------------------------------------------------------------


def _to_out(row: Suppression) -> SuppressionOut:
    if row.domain is not None:
        return SuppressionOut(id=row.id, kind="domain", value=row.domain, created_at=row.created_at)
    value = decrypt_address(row.address_encrypted) if row.address_encrypted else "(hidden)"
    return SuppressionOut(id=row.id, kind="address", value=value, created_at=row.created_at)


@router.get("/suppressions", response_model=list[SuppressionOut])
def list_suppressions(auth: AuthContext = Depends(get_auth), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Suppression)
        .where(Suppression.workspace_id == auth.workspace_id)
        .order_by(Suppression.created_at.desc(), Suppression.id)
    ).all()
    return [_to_out(row) for row in rows]


@router.post("/suppressions", response_model=SuppressionOut)
def add_suppression(
    body: SuppressionIn,
    response: Response,
    auth: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
):
    """Add one email address or one domain (which also covers its subdomains)."""
    value = normalize_address(body.value).removeprefix("@")
    if "@" in value:
        if not _ADDRESS.match(value):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Not a valid email address")
        match = Suppression.address_hash == hash_address(value)
        row = Suppression(
            workspace_id=auth.workspace_id,
            address_hash=hash_address(value),
            address_encrypted=encrypt_address(value),
        )
    else:
        if not _DOMAIN.match(value) or len(value) > 253:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "Enter an email address or a domain such as example.com",
            )
        match = Suppression.domain == value
        row = Suppression(workspace_id=auth.workspace_id, domain=value)

    def existing() -> Suppression | None:
        return db.scalar(
            select(Suppression).where(Suppression.workspace_id == auth.workspace_id, match)
        )

    if found := existing():
        return _to_out(found)
    count = len(
        db.scalars(
            select(Suppression.id).where(Suppression.workspace_id == auth.workspace_id)
        ).all()
    )
    if count >= MAX_SUPPRESSIONS:
        raise HTTPException(status.HTTP_409_CONFLICT, "The do-not-track list is full")
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()  # added by a concurrent request
        return _to_out(existing())
    response.status_code = status.HTTP_201_CREATED
    return _to_out(row)


@router.delete("/suppressions/{suppression_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_suppression(
    suppression_id: uuid.UUID,
    auth: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
):
    result = db.execute(
        delete(Suppression).where(
            Suppression.id == suppression_id, Suppression.workspace_id == auth.workspace_id
        )
    )
    db.commit()
    if result.rowcount == 0:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not on the list")


# --- Disconnect and delete ------------------------------------------------------------------


def _forget_gmail(db: Session, workspace_id: uuid.UUID) -> tuple[int, bool]:
    """Revoke every Gmail grant at Google and erase the stored tokens. Returns (count, all ok)."""
    count, all_revoked = 0, True
    for row in _gmail_accounts(db, workspace_id):
        if row.refresh_token_encrypted is None:
            continue
        count += 1
        all_revoked = gmail.revoke_grant(row) and all_revoked
        row.refresh_token_encrypted = None
        row.granted_scopes = None
        row.state = "disconnected"
    return count, all_revoked


@router.post("/account/gmail/disconnect")
def disconnect_gmail(auth: AuthContext = Depends(get_auth), db: Session = Depends(get_db)):
    """Give up Gmail access. Tracking keeps working; Sent copies are no longer cleaned."""
    count, all_revoked = _forget_gmail(db, auth.workspace_id)
    db.add(
        AuditLog(
            workspace_id=auth.workspace_id,
            actor_user_id=auth.user.id,
            action="gmail_disconnected",
            detail={"accounts": count, "revoked_at_google": all_revoked},
        )
    )
    db.commit()
    return {"disconnected": count, "revoked_at_google": all_revoked}


@router.delete("/account")
def delete_account(
    body: DeleteIn,
    response: Response,
    auth: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
):
    """Permanently delete the user, their workspace and everything tracked in it.

    The database removes messages, recipients, links, events, outcomes, reminders, the
    do-not-track list, usage and sessions along with the workspace and user rows. Tracked
    links already in sent emails stop redirecting. There is no recovery period.
    """
    # P0 workspaces have exactly one member; a shared workspace must not vanish with one user.
    members = db.scalars(
        select(WorkspaceMember.user_id).where(WorkspaceMember.workspace_id == auth.workspace_id)
    ).all()
    if set(members) != {auth.user.id}:
        raise HTTPException(status.HTTP_409_CONFLICT, "Remove the other members first")
    _, all_revoked = _forget_gmail(db, auth.workspace_id)
    # Kept after the delete, with no personal data: that a deletion happened, and when.
    db.add(AuditLog(action="account_deleted", detail={"revoked_at_google": all_revoked}))
    db.execute(delete(Workspace).where(Workspace.id == auth.workspace_id))
    db.execute(delete(User).where(User.id == auth.user.id))
    db.commit()
    response.delete_cookie(SESSION_COOKIE)
    return {"deleted": True, "revoked_at_google": all_revoked}
