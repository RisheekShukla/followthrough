import uuid

from sqlalchemy import select

from app.core.security import decrypt_address, hash_token
from app.models import ConnectedAccount, Message, RecipientBinding, TrackedLink, Usage

URL = "/v1/tracked-messages"


def payload(**overrides):
    body = {
        "idempotency_key": "draft-0001",
        "account_address": "Alice@Example.com",
        "recipient_address": "Recipient@Example.org",
        "subject": "Proposal",
        "links": [
            {"url": "https://example.org/deck?id=1"},
            {"url": "http://insecure.example.org/"},
            {"url": "https://user:pw@example.org/"},
            {"url": "mailto:someone@example.org"},
            {"url": "https://example.org/pricing"},
        ],
    }
    body.update(overrides)
    return body


def register(client, headers, **overrides):
    return client.post(URL, json=payload(**overrides), headers=headers)


def test_register_returns_opaque_urls_and_skips_unsafe_links(client, alice):
    response = register(client, alice)
    assert response.status_code == 201, response.text
    body = response.json()

    assert body["status"] == "prepared"
    assert body["pixel_url"].startswith("http://localhost:8000/p/")
    assert body["pixel_url"].endswith(".png")
    assert [link["position"] for link in body["links"]] == [0, 1, 4]
    assert all(link["tracked_url"].startswith("http://localhost:8000/r/") for link in body["links"])
    assert {(s["position"], s["reason"]) for s in body["skipped_links"]} == {
        (2, "embedded_credentials"),
        (3, "not_a_web_link"),
    }

    # Nothing identifying appears in the public URLs.
    public = body["pixel_url"] + "".join(link["tracked_url"] for link in body["links"])
    for secret in ("recipient", "example.org", "Proposal", body["message_id"]):
        assert secret not in public


def test_database_holds_hashes_and_ciphertext_only(client, db, alice):
    body = register(client, alice).json()
    pixel_token = body["pixel_url"].rsplit("/", 1)[1].removesuffix(".png")
    link_token = body["links"][0]["tracked_url"].rsplit("/", 1)[1]

    binding = db.scalar(select(RecipientBinding))
    assert binding.opaque_token_hash == hash_token(pixel_token)
    assert pixel_token != binding.opaque_token_hash
    assert b"recipient@example.org" not in binding.recipient_address_encrypted
    assert decrypt_address(binding.recipient_address_encrypted) == "recipient@example.org"

    links = db.scalars(select(TrackedLink).order_by(TrackedLink.position)).all()
    assert [link.validated_destination for link in links] == [
        "https://example.org/deck?id=1",
        "http://insecure.example.org/",
        "https://example.org/pricing",
    ]
    assert links[0].token_hash == hash_token(link_token)

    account = db.scalar(select(ConnectedAccount))
    assert (account.provider, account.external_account_id) == ("gmail", "alice@example.com")


def test_replay_is_idempotent(client, db, alice):
    first = register(client, alice)
    second = register(client, alice)
    assert (first.status_code, second.status_code) == (201, 200)
    assert first.json() == second.json()
    assert len(db.scalars(select(Message)).all()) == 1
    assert len(db.scalars(select(TrackedLink)).all()) == 3


def test_replay_with_a_different_body_conflicts(client, alice):
    register(client, alice)
    response = register(client, alice, recipient_address="other@example.org")
    assert response.status_code == 409


def test_same_idempotency_key_in_another_workspace_is_independent(client, alice, bob):
    first = register(client, alice).json()
    second = register(client, bob)
    assert second.status_code == 201
    assert second.json()["message_id"] != first["message_id"]
    assert second.json()["pixel_url"] != first["pixel_url"]


def test_invalid_requests_are_rejected(client, alice):
    assert register(client, alice, recipient_address="not-an-email").status_code == 422
    assert register(client, alice, provider="outlook").status_code == 422
    too_many = [{"url": "https://example.org/"}] * 51
    assert register(client, alice, links=too_many).status_code == 422


def set_status(client, headers, message_id, status, **extra):
    return client.patch(
        f"{URL}/{message_id}/status", json={"status": status, **extra}, headers=headers
    )


def usage_count(db):
    db.expire_all()
    return db.scalar(select(Usage.usage_count)) or 0


def test_sent_is_recorded_once_and_consumes_quota(client, db, alice):
    message_id = register(client, alice).json()["message_id"]
    assert usage_count(db) == 0  # preparing a draft is free

    response = set_status(client, alice, message_id, "sent", provider_message_id="gm-1")
    assert response.status_code == 200
    body = response.json()
    assert (body["status"], body["status_source"]) == ("sent", "observed")
    assert body["sent_at"] is not None

    repeat = set_status(client, alice, message_id, "sent")
    assert repeat.status_code == 200
    assert repeat.json()["sent_at"] == body["sent_at"]
    assert usage_count(db) == 1
    assert db.scalar(select(Message.provider_message_id)) == "gm-1"


def test_undo_send_cancels_and_returns_quota(client, db, alice):
    message_id = register(client, alice).json()["message_id"]
    set_status(client, alice, message_id, "sent")
    assert set_status(client, alice, message_id, "cancelled").json()["status"] == "cancelled"
    assert usage_count(db) == 0
    # A cancelled message cannot come back.
    assert set_status(client, alice, message_id, "sent").status_code == 409


def test_discarded_draft_can_be_cancelled(client, db, alice):
    message_id = register(client, alice).json()["message_id"]
    assert set_status(client, alice, message_id, "cancelled").status_code == 200
    assert usage_count(db) == 0


def test_unsupported_status_values_are_rejected(client, alice):
    message_id = register(client, alice).json()["message_id"]
    assert set_status(client, alice, message_id, "expired").status_code == 422
    assert set_status(client, alice, message_id, "prepared").status_code == 422


def test_other_workspaces_cannot_see_or_change_a_message(client, db, alice, bob):
    message_id = register(client, alice).json()["message_id"]

    assert set_status(client, bob, message_id, "sent").status_code == 404
    assert set_status(client, bob, str(uuid.uuid4()), "sent").status_code == 404
    db.expire_all()
    assert db.scalar(select(Message.status)) == "prepared"
    assert usage_count(db) == 0
