"""Opaque tokens, recipient address protection and session tokens.

Tracking tokens are derived, not random: HMAC(TOKEN_KEY, message_id + purpose). That lets an
idempotent replay of message registration return the same URLs while the database stores only
SHA-256 hashes. Message ids are random UUIDs, so tokens are unguessable even with the key.
"""

import base64
import hashlib
import hmac
import os
import secrets
import uuid

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def derive_token(message_id: uuid.UUID, purpose: str) -> str:
    key = get_settings().token_key.encode()
    return _b64(hmac.new(key, f"{message_id}:{purpose}".encode(), hashlib.sha256).digest())


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def normalize_address(address: str) -> str:
    return address.strip().lower()


def hash_address(address: str) -> str:
    """Keyed hash: a plain hash of an email address can be reversed by guessing."""
    key = get_settings().recipient_hmac_key.encode()
    return hmac.new(key, normalize_address(address).encode(), hashlib.sha256).hexdigest()


def encrypt_address(address: str) -> bytes:
    nonce = os.urandom(12)
    aes = AESGCM(get_settings().recipient_enc_key_bytes)
    return nonce + aes.encrypt(nonce, normalize_address(address).encode(), None)


def decrypt_address(blob: bytes) -> str:
    aes = AESGCM(get_settings().recipient_enc_key_bytes)
    return aes.decrypt(blob[:12], blob[12:], None).decode()


def encrypt_secret(value: str) -> bytes:
    """Encrypt a stored credential such as an OAuth refresh token."""
    nonce = os.urandom(12)
    aes = AESGCM(get_settings().recipient_enc_key_bytes)
    return nonce + aes.encrypt(nonce, value.encode(), b"secret")


def decrypt_secret(blob: bytes) -> str:
    aes = AESGCM(get_settings().recipient_enc_key_bytes)
    return aes.decrypt(blob[:12], blob[12:], b"secret").decode()
