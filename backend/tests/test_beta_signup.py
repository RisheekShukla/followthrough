import pytest
from sqlalchemy import select

from app.api.public import beta
from app.models import BetaSignup


@pytest.fixture(autouse=True)
def fresh_limiter():
    beta._recent.clear()
    yield
    beta._recent.clear()


def join(client, **body):
    return client.post("/v1/beta-signups", json=body)


def test_signup_is_stored_tidied_and_needs_no_session(client, db):
    response = join(client, email="Priya@Acme.com", company="  Acme   Corp ", role="Sales lead")
    assert (response.status_code, response.json()) == (202, {"ok": True})
    row = db.scalar(select(BetaSignup))
    assert (row.email, row.company, row.role) == ("priya@acme.com", "Acme Corp", "Sales lead")


def test_company_and_role_are_optional(client, db):
    assert join(client, email="solo@example.com", company="", role=None).status_code == 202
    row = db.scalar(select(BetaSignup))
    assert (row.company, row.role) == (None, None)


def test_signing_up_twice_looks_the_same_and_keeps_one_row(client, db):
    first = join(client, email="priya@acme.com", company="Acme")
    second = join(client, email="PRIYA@acme.com", company="Other")
    assert (first.status_code, first.json()) == (second.status_code, second.json())
    rows = db.scalars(select(BetaSignup)).all()
    assert [(row.email, row.company) for row in rows] == [("priya@acme.com", "Acme")]


def test_bad_input_is_rejected(client):
    assert join(client, email="not-an-email").status_code == 422
    assert join(client, company="Acme").status_code == 422
    assert join(client, email="a@example.com", company="x" * 121).status_code == 422
    assert join(client, email="a@example.com", role="x" * 81).status_code == 422


def test_a_bot_that_fills_the_hidden_field_is_ignored_quietly(client, db):
    response = join(client, email="bot@example.com", website="https://spam.example")
    assert (response.status_code, response.json()) == (202, {"ok": True})
    assert db.scalar(select(BetaSignup)) is None


def test_one_address_cannot_flood_the_form(client, db):
    for n in range(beta.MAX_PER_WINDOW):
        assert join(client, email=f"user{n}@example.com").status_code == 202
    assert join(client, email="one-too-many@example.com").status_code == 429
    assert len(db.scalars(select(BetaSignup)).all()) == beta.MAX_PER_WINDOW
