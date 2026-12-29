"""Minimal Gmail API client for Sent-copy cleaning.

Scope: the full-mailbox scope. It is the only one that allows permanently deleting a message,
which Sent-copy cleaning needs (PRD 4.2). The code here uses it for exactly four things: find a
tracked message in Sent, read it, save a clean copy, and delete the original. Nothing reads the
inbox or any message we did not track.
"""

import base64
import json
import uuid
from datetime import UTC, datetime

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decrypt_secret, encrypt_secret
from app.models import ConnectedAccount, User, WorkspaceMember

GMAIL_SCOPE = "https://mail.google.com/"
API = "https://gmail.googleapis.com/gmail/v1/users/me"
UPLOAD_API = "https://gmail.googleapis.com/upload/gmail/v1/users/me"
TOKEN_URL = "https://oauth2.googleapis.com/token"


class GmailError(Exception):
    pass


class GmailNotConnected(GmailError):
    pass


class GmailNotFound(GmailError):
    pass


def _b64url_decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


class GmailClient:
    def __init__(self, access_token: str, http: httpx.Client | None = None):
        self._http = http or httpx.Client(timeout=30)
        self._headers = {"Authorization": f"Bearer {access_token}"}

    def _call(self, method: str, url: str, **kwargs) -> dict:
        headers = {**self._headers, **kwargs.pop("headers", {})}
        response = self._http.request(method, url, headers=headers, **kwargs)
        if response.status_code == 404:
            raise GmailNotFound(f"Gmail {method} failed (404)")
        if response.status_code >= 400:
            raise GmailError(
                f"Gmail {method} failed ({response.status_code}): {response.text[:300]}"
            )
        return response.json() if response.content else {}

    def search(self, query: str, max_results: int = 10) -> list[str]:
        data = self._call("GET", f"{API}/messages", params={"q": query, "maxResults": max_results})
        return [item["id"] for item in data.get("messages", [])]

    def get_raw(self, message_id: str) -> tuple[bytes, list[str], str]:
        """Return (raw MIME bytes, label ids, thread id)."""
        data = self._call("GET", f"{API}/messages/{message_id}", params={"format": "raw"})
        return _b64url_decode(data["raw"]), data.get("labelIds", []), data["threadId"]

    def get_labels(self, message_id: str) -> tuple[list[str], str]:
        data = self._call("GET", f"{API}/messages/{message_id}", params={"format": "minimal"})
        return data.get("labelIds", []), data["threadId"]

    def insert(self, raw: bytes, thread_id: str, label_ids: list[str]) -> str:
        """Save a message straight into the mailbox (no sending), keeping its original date."""
        boundary = f"clean-copy-{uuid.uuid4().hex}"
        metadata = json.dumps({"threadId": thread_id, "labelIds": label_ids}).encode()
        body = b"".join(
            [
                f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode(),
                metadata,
                f"\r\n--{boundary}\r\nContent-Type: message/rfc822\r\n\r\n".encode(),
                raw,
                f"\r\n--{boundary}--".encode(),
            ]
        )
        data = self._call(
            "POST",
            f"{UPLOAD_API}/messages",
            params={"uploadType": "multipart", "internalDateSource": "dateHeader"},
            headers={"Content-Type": f"multipart/related; boundary={boundary}"},
            content=body,
        )
        return data["id"]

    def send(self, raw: bytes) -> tuple[str, str]:
        """Send a message. Used only by the trial script; the product sends through Gmail's UI."""
        payload = {"raw": base64.urlsafe_b64encode(raw).decode()}
        data = self._call("POST", f"{API}/messages/send", json=payload)
        return data["id"], data["threadId"]

    def trash(self, message_id: str) -> None:
        self._call("POST", f"{API}/messages/{message_id}/trash")

    def delete(self, message_id: str) -> None:
        """Permanent and immediate. Callers must have verified the replacement first."""
        self._call("DELETE", f"{API}/messages/{message_id}")


def store_gmail_grant(
    db: Session, auth_subject: str, mailbox_email: str, refresh_token: str, scopes: str
) -> ConnectedAccount:
    """Attach a Gmail grant to the signed-in user's workspace."""
    workspace_id = db.scalar(
        select(WorkspaceMember.workspace_id)
        .join(User, User.id == WorkspaceMember.user_id)
        .where(User.auth_subject == auth_subject)
        .order_by(WorkspaceMember.created_at)
        .limit(1)
    )
    values = {
        "refresh_token_encrypted": encrypt_secret(refresh_token),
        "granted_scopes": scopes,
        "token_updated_at": datetime.now(UTC),
        "state": "active",
    }
    stmt = insert(ConnectedAccount).values(
        workspace_id=workspace_id,
        provider="gmail",
        external_account_id=mailbox_email.lower(),
        **values,
    )
    db.execute(
        stmt.on_conflict_do_update(
            index_elements=["workspace_id", "provider", "external_account_id"], set_=values
        )
    )
    db.commit()
    return db.scalar(
        select(ConnectedAccount).where(
            ConnectedAccount.workspace_id == workspace_id,
            ConnectedAccount.provider == "gmail",
            ConnectedAccount.external_account_id == mailbox_email.lower(),
        )
    )


def client_for_account(account: ConnectedAccount, http: httpx.Client | None = None) -> GmailClient:
    """Exchange the stored refresh token for a short-lived access token."""
    if account.refresh_token_encrypted is None or account.state != "active":
        raise GmailNotConnected("Gmail is not connected for this account")
    settings = get_settings()
    http = http or httpx.Client(timeout=30)
    response = http.post(
        TOKEN_URL,
        data={
            "grant_type": "refresh_token",
            "refresh_token": decrypt_secret(account.refresh_token_encrypted),
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
        },
    )
    if response.status_code >= 400:
        # Typically `invalid_grant`: access was revoked, or the 7-day testing-mode limit passed.
        raise GmailNotConnected(f"Gmail access needs reconnecting ({response.status_code})")
    return GmailClient(response.json()["access_token"], http)


REVOKE_URL = "https://oauth2.googleapis.com/revoke"


def revoke_grant(account: ConnectedAccount, http: httpx.Client | None = None) -> bool:
    """Ask Google to cancel the stored grant. Returns False if Google could not be reached.

    Callers forget the stored token whatever the answer: a token Google already considers
    invalid (400) is as good as revoked, and one we could not revoke must still not be kept.
    """
    if account.refresh_token_encrypted is None:
        return True
    try:
        response = (http or httpx.Client(timeout=15)).post(
            REVOKE_URL, data={"token": decrypt_secret(account.refresh_token_encrypted)}
        )
    except httpx.HTTPError:
        return False
    return response.status_code in (200, 400)
