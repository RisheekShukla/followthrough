import html
import re
from datetime import UTC, datetime

from authlib.integrations.starlette_client import OAuth, OAuthError
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.auth import (
    SESSION_COOKIE,
    AuthContext,
    exchange_extension_code,
    exchange_login_code,
    get_auth,
    issue_extension_code,
    issue_login_code,
    login_user,
)
from app.core.config import get_settings
from app.core.db import get_db
from app.models import AuthSession, ConnectedAccount
from app.services.gmail import GMAIL_SCOPE, store_gmail_grant

router = APIRouter(prefix="/v1", tags=["auth"])

oauth = OAuth()
_settings = get_settings()
if _settings.google_client_id:
    oauth.register(
        name="google",
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_id=_settings.google_client_id,
        client_secret=_settings.google_client_secret,
        client_kwargs={"scope": "openid email"},
    )

_CONNECT_FLAG = "gmail_connect"
_EXTENSION_REDIRECT = "extension_redirect"
# Chrome gives every extension a private https://<extension id>.chromiumapp.org/ address that
# only that extension can read. Sign-in results are only ever sent to an address of this shape.
_EXTENSION_REDIRECT_PATTERN = re.compile(r"^https://([a-p]{32})\.chromiumapp\.org/[\w/-]*$")
_CONNECTED_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Gmail connected</title></head>
<body style="font-family:system-ui,sans-serif;max-width:32rem;margin:15vh auto;padding:0 1rem">
<h1 style="font-size:1.25rem">Gmail connected</h1>
<p>{email} is now connected. You can close this tab.</p>
</body></html>"""


def _set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=settings.session_ttl_hours * 3600,
        httponly=True,
        samesite="lax",
        secure=settings.is_production,
    )


def _google():
    client = oauth.create_client("google")
    if client is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Google sign-in not configured")
    return client


async def _start(request: Request, connect_gmail: bool):
    """Begin Google sign-in, optionally asking for Gmail access in the same consent.

    `access_type=offline` with `prompt=consent` makes Google return a refresh token every time,
    which is what lets the server clean the Sent copy after the user has closed the tab.
    """
    redirect_uri = get_settings().google_redirect_uri
    if not connect_gmail:
        request.session.pop(_CONNECT_FLAG, None)
        return await _google().authorize_redirect(request, redirect_uri)
    request.session[_CONNECT_FLAG] = True
    return await _google().authorize_redirect(
        request,
        redirect_uri,
        scope=f"openid email {GMAIL_SCOPE}",
        access_type="offline",
        prompt="consent",
        include_granted_scopes="true",
    )


@router.get("/auth/google/login")
async def google_login(request: Request):
    request.session.pop(_EXTENSION_REDIRECT, None)
    return await _start(request, connect_gmail=False)


@router.get("/auth/google/gmail/connect")
async def gmail_connect(request: Request):
    """Sign in and grant Gmail access in one step (needed for Sent-copy cleaning, PRD 4.2)."""
    request.session.pop(_EXTENSION_REDIRECT, None)
    return await _start(request, connect_gmail=True)


@router.get("/auth/extension/start")
async def extension_start(request: Request, redirect_uri: str, connect_gmail: bool = True):
    """Sign-in for the browser extension (opened through chrome.identity.launchWebAuthFlow).

    Ends by redirecting to the extension's private chromiumapp.org address with a one-time code,
    which the extension exchanges for its own session token.
    """
    match = _EXTENSION_REDIRECT_PATTERN.match(redirect_uri)
    allowed = get_settings().allowed_extension_ids
    if not match or (allowed and match.group(1) not in allowed):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unrecognised extension")
    request.session[_EXTENSION_REDIRECT] = redirect_uri
    return await _start(request, connect_gmail=connect_gmail)


@router.get("/auth/google/callback")
async def google_callback(request: Request, db: Session = Depends(get_db)):
    connect_gmail = request.session.pop(_CONNECT_FLAG, None)
    extension_redirect = request.session.pop(_EXTENSION_REDIRECT, None)
    try:
        token = await _google().authorize_access_token(request)
    except OAuthError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Google sign-in failed") from exc
    info = token.get("userinfo") or {}
    if not info.get("sub") or not info.get("email") or not info.get("email_verified"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Google account email is not verified")
    auth_subject = f"google:{info['sub']}"
    session_token = await run_in_threadpool(login_user, db, auth_subject, info["email"])

    if connect_gmail:
        scopes = token.get("scope", "")
        if GMAIL_SCOPE not in scopes.split() or not token.get("refresh_token"):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "Gmail access was not granted. Please try again and tick the Gmail permission.",
            )
        await run_in_threadpool(
            store_gmail_grant, db, auth_subject, info["email"], token["refresh_token"], scopes
        )

    if extension_redirect:
        code = await run_in_threadpool(issue_extension_code, db, auth_subject)
        return RedirectResponse(f"{extension_redirect}?code={code}", status_code=302)

    if connect_gmail:
        response = HTMLResponse(_CONNECTED_PAGE.format(email=html.escape(info["email"])))
        _set_session_cookie(response, session_token)
        return response
    # The dashboard lives on its own origin, so a cookie set here would not reach it. It gets a
    # one-time code instead and swaps it, server to server, for its own session token.
    code = await run_in_threadpool(issue_login_code, db, auth_subject, "web")
    dashboard = get_settings().dashboard_url.rstrip("/")
    return RedirectResponse(f"{dashboard}/auth/complete?code={code}", status_code=302)


class ExtensionTokenIn(BaseModel):
    code: str = Field(min_length=20, max_length=200)


@router.post("/auth/extension/token")
def extension_token(body: ExtensionTokenIn, db: Session = Depends(get_db)):
    """Exchange the one-time sign-in code for the extension's session token."""
    result = exchange_extension_code(db, body.code)
    if result is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired code")
    token, email = result
    return {"token": token, "email": email}


@router.post("/auth/web/token")
def web_token(body: ExtensionTokenIn, db: Session = Depends(get_db)):
    """Exchange the one-time sign-in code for the dashboard's session token."""
    result = exchange_login_code(db, body.code, "web")
    if result is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired code")
    token, email = result
    return {"token": token, "email": email}


class DevLoginIn(BaseModel):
    email: EmailStr


@router.post("/auth/dev-login")
def dev_login(body: DevLoginIn, response: Response, db: Session = Depends(get_db)):
    """Local and test use only; settings refuse to enable this in production."""
    if not get_settings().dev_login_enabled:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    token = login_user(db, f"dev:{body.email.lower()}", body.email.lower())
    _set_session_cookie(response, token)
    return {"token": token}


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response, auth: AuthContext = Depends(get_auth), db: Session = Depends(get_db)
):
    db.execute(
        update(AuthSession)
        .where(AuthSession.id == auth.session_id)
        .values(revoked_at=datetime.now(UTC))
    )
    db.commit()
    response.delete_cookie(SESSION_COOKIE)


@router.get("/me")
def me(auth: AuthContext = Depends(get_auth), db: Session = Depends(get_db)):
    gmail_connected = db.scalar(
        select(ConnectedAccount.id)
        .where(
            ConnectedAccount.workspace_id == auth.workspace_id,
            ConnectedAccount.provider == "gmail",
            ConnectedAccount.state == "active",
            ConnectedAccount.refresh_token_encrypted.is_not(None),
        )
        .limit(1)
    )
    return {
        "user_id": auth.user.id,
        "email": auth.user.email,
        "workspace_id": auth.workspace_id,
        "gmail_connected": gmail_connected is not None,
    }
