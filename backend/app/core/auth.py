"""Session authentication and the workspace boundary.

Every management route depends on `get_auth`, which yields the caller's workspace id. Queries
must filter on that id; nothing else decides which tenant's rows are visible.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import hash_token, new_session_token
from app.models import AuthSession, Subscription, User, Workspace, WorkspaceMember

SESSION_COOKIE = "sid"


@dataclass(frozen=True)
class AuthContext:
    user: User
    workspace_id: uuid.UUID
    session_id: uuid.UUID


def _read_token(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip() or None
    return request.cookies.get(SESSION_COOKIE)


def get_auth(request: Request, db: Session = Depends(get_db)) -> AuthContext:
    token = _read_token(request)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    row = db.execute(
        select(AuthSession, User, WorkspaceMember.workspace_id)
        .join(User, User.id == AuthSession.user_id)
        .join(WorkspaceMember, WorkspaceMember.user_id == User.id)
        .where(
            AuthSession.token_hash == hash_token(token),
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > datetime.now(UTC),
        )
        .order_by(WorkspaceMember.created_at)
        .limit(1)
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    session, user, workspace_id = row
    return AuthContext(user=user, workspace_id=workspace_id, session_id=session.id)


def login_user(db: Session, auth_subject: str, email: str, kind: str = "web") -> str:
    """Find or create the user (with their single workspace) and return a new session token."""
    user = db.scalar(select(User).where(User.auth_subject == auth_subject))
    if user is None:
        user = User(auth_subject=auth_subject, email=email)
        workspace = Workspace(name=email)
        db.add_all([user, workspace])
        db.flush()
        db.add_all(
            [
                WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role="owner"),
                Subscription(workspace_id=workspace.id, plan="free", status="active"),
            ]
        )
    token = new_session_token()
    ttl = timedelta(hours=get_settings().session_ttl_hours)
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_token(token),
            kind=kind,
            expires_at=datetime.now(UTC) + ttl,
        )
    )
    db.commit()
    return token


EXTENSION_CODE_TTL = timedelta(seconds=60)


def _code_hash(code: str, kind: str) -> str:
    # A different hash input from session tokens, so a sign-in code can never be used as one,
    # and a different one per kind, so a dashboard code cannot be redeemed by an extension.
    return hash_token(f"{kind}-code:{code}")


def issue_login_code(db: Session, auth_subject: str, kind: str) -> str:
    """Create a single-use, 60-second code that a client swaps for its own session token.

    Used where the sign-in ends on a different origin from the API (the browser extension and
    the dashboard), so the session token itself never travels in a URL.
    """
    user = db.scalar(select(User).where(User.auth_subject == auth_subject))
    code = new_session_token()
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=_code_hash(code, kind),
            kind=kind,
            expires_at=datetime.now(UTC) + EXTENSION_CODE_TTL,
        )
    )
    db.commit()
    return code


def issue_extension_code(db: Session, auth_subject: str) -> str:
    return issue_login_code(db, auth_subject, "extension")


def exchange_extension_code(db: Session, code: str) -> tuple[str, str] | None:
    return exchange_login_code(db, code, "extension")


def exchange_login_code(db: Session, code: str, kind: str) -> tuple[str, str] | None:
    """Return (session token, user email), or None if the code is unknown, used or expired."""
    row = db.execute(
        select(AuthSession, User)
        .join(User, User.id == AuthSession.user_id)
        .where(
            AuthSession.token_hash == _code_hash(code, kind),
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > datetime.now(UTC),
        )
        .with_for_update(of=AuthSession)
    ).first()
    if row is None:
        return None
    pending, user = row
    pending.revoked_at = datetime.now(UTC)
    token = new_session_token()
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_token(token),
            kind=kind,
            expires_at=datetime.now(UTC) + timedelta(hours=get_settings().session_ttl_hours),
        )
    )
    db.commit()
    return token, user.email
