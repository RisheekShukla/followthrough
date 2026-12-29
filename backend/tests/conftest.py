import os

from sqlalchemy.engine import make_url

# Point the app at a dedicated test database before anything imports settings.
_base = make_url(
    os.environ.get("DATABASE_URL", "postgresql+psycopg://mail:mail@localhost:5433/mail")
)
TEST_URL = _base.set(database="mail_test")
os.environ["DATABASE_URL"] = TEST_URL.render_as_string(hide_password=False)
os.environ["ENVIRONMENT"] = "test"
os.environ["DEV_LOGIN_ENABLED"] = "true"
os.environ["SENT_COPY_CLEANING_ENABLED"] = "false"  # no background Gmail calls in tests
os.environ["PUBLIC_BASE_URL"] = "http://localhost:8000"  # not whatever the developer's .env says
os.environ["SWEEP_INTERVAL_SECONDS"] = "0"  # tests call the sweep themselves
os.environ["SAFE_BROWSING_API_KEY"] = ""  # never call Google from tests, whatever .env says
os.environ.setdefault("SECRET_KEY", "test-secret-key-" + "x" * 32)
os.environ.setdefault("TOKEN_KEY", "test-token-key-" + "x" * 32)
os.environ.setdefault("RECIPIENT_HMAC_KEY", "test-hmac-key-" + "x" * 32)
os.environ.setdefault("RECIPIENT_ENC_KEY", "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=")

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.db import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    """Create the test database and prove the migration runs up, down and up again."""
    admin = create_engine(_base.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = 'mail_test'"))
        if not exists:
            conn.execute(text("CREATE DATABASE mail_test"))
    admin.dispose()

    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield


@pytest.fixture
def db():
    """A session inside a transaction that is rolled back after each test."""
    connection = engine.connect()
    outer = connection.begin()
    session = Session(connection, expire_on_commit=False, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        outer.rollback()
        connection.close()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _login(client: TestClient, email: str) -> dict[str, str]:
    response = client.post("/v1/auth/dev-login", json={"email": email})
    assert response.status_code == 200, response.text
    client.cookies.clear()
    return {"Authorization": f"Bearer {response.json()['token']}"}


@pytest.fixture
def alice(client):
    return _login(client, "alice@example.com")


@pytest.fixture
def bob(client):
    return _login(client, "bob@example.com")
