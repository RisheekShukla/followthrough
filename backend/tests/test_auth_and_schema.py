from sqlalchemy import inspect, select

from app.core.config import get_settings
from app.core.db import engine
from app.models import Base, Subscription, WorkspaceMember


def test_migration_creates_every_model_table():
    tables = set(inspect(engine).get_table_names())
    assert set(Base.metadata.tables) <= tables


def test_requests_without_a_session_are_rejected(client):
    assert client.get("/v1/me").status_code == 401
    assert client.get("/v1/me", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.post("/v1/tracked-messages", json={}).status_code == 401


def test_first_login_creates_one_workspace_on_the_free_plan(client, db, alice):
    me = client.get("/v1/me", headers=alice).json()
    assert me["email"] == "alice@example.com"

    members = db.scalars(select(WorkspaceMember)).all()
    assert [(str(m.workspace_id), m.role) for m in members] == [(me["workspace_id"], "owner")]
    assert db.scalar(select(Subscription.plan)) == "free"

    # Logging in again reuses the same workspace.
    again = client.post("/v1/auth/dev-login", json={"email": "alice@example.com"}).json()
    client.cookies.clear()
    me_again = client.get("/v1/me", headers={"Authorization": f"Bearer {again['token']}"}).json()
    assert me_again["workspace_id"] == me["workspace_id"]


def test_session_cookie_also_authenticates(client):
    client.post("/v1/auth/dev-login", json={"email": "carol@example.com"})
    assert client.get("/v1/me").json()["email"] == "carol@example.com"


def test_logout_revokes_the_session(client, alice):
    assert client.post("/v1/auth/logout", headers=alice).status_code == 204
    assert client.get("/v1/me", headers=alice).status_code == 401


def test_dev_login_is_hidden_when_disabled(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "dev_login_enabled", False)
    response = client.post("/v1/auth/dev-login", json={"email": "x@example.com"})
    assert response.status_code == 404


def test_google_login_is_wired_or_reports_unconfigured(client):
    # Without client credentials the route must fail closed rather than crash.
    if get_settings().google_client_id is None:
        assert client.get("/v1/auth/google/login", follow_redirects=False).status_code == 503
