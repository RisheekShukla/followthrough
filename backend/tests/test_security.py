import uuid

import pytest
from pydantic import ValidationError

from app.core import security
from app.core.config import Settings


def test_tokens_are_deterministic_and_purpose_bound():
    message_id = uuid.uuid4()
    pixel = security.derive_token(message_id, "pixel")
    assert pixel == security.derive_token(message_id, "pixel")
    assert pixel != security.derive_token(message_id, "link:0")
    assert pixel != security.derive_token(uuid.uuid4(), "pixel")
    assert str(message_id) not in pixel
    assert len(pixel) == 43  # 32 bytes, base64url, unpadded


def test_token_hash_is_sha256_hex():
    assert len(security.hash_token("abc")) == 64
    assert security.hash_token("abc") != "abc"


def test_address_encryption_round_trips_and_is_randomised():
    first = security.encrypt_address("Person@Example.com ")
    second = security.encrypt_address("person@example.com")
    assert first != second
    assert b"person@example.com" not in first
    assert security.decrypt_address(first) == "person@example.com"


def test_address_hash_is_keyed_and_normalised():
    import hashlib

    hashed = security.hash_address(" Person@Example.com")
    assert hashed == security.hash_address("person@example.com")
    assert hashed != hashlib.sha256(b"person@example.com").hexdigest()


def test_dev_login_is_refused_in_production():
    with pytest.raises(ValidationError):
        Settings(environment="production", dev_login_enabled=True)
