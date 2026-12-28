import pytest

from app.services.links import link_rejection

LONG_VALUE = "A1b2C3d4" * 9  # 72 characters

ELIGIBLE = [
    ("https://example.org/deck", "our deck"),
    ("https://example.org/deck?id=42&utm_source=email", "View the proposal"),
    ("https://docs.google.com/document/d/1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789abcdEFG/edit", "Doc"),
    ("https://calendly.com/someone/30min", "Book a time"),
    ("https://example.org/pricing", None),
    ("http://example.org/", "site"),
    ("HTTP://www.example.org/page?x=1", "our website"),
    ("https://example.org/confirmation-of-order", "Order details"),
]

REJECTED = [
    ("mailto:someone@example.org", "email me", "not_a_web_link"),
    ("tel:+911234567890", "call", "not_a_web_link"),
    ("#section", "jump", "not_a_web_link"),
    ("https://", "broken", "invalid_url"),
    ("javascript:alert(1)", "click", "not_a_web_link"),
    ("ftp://example.org/file", "file", "not_a_web_link"),
    ("http://user:pw@example.org/", "login", "embedded_credentials"),
    ("https://user:pw@example.org/", "login", "embedded_credentials"),
    ("https://example.org/" + "a" * 2100, "long", "too_long"),
    # Visible text is itself a URL or domain.
    ("https://example.org/deck", "https://example.org/deck", "text_is_url"),
    ("https://example.org/deck", "www.example.org", "text_is_url"),
    ("https://example.org/deck", " example.org/deck ", "text_is_url"),
    ("https://example.org/", "Example.org", "text_is_url"),
    # Unsubscribe and preference links.
    ("https://example.org/unsubscribe?u=1", "click here", "unsubscribe"),
    ("https://example.org/u/1", "Unsubscribe", "unsubscribe"),
    ("https://example.org/opt-out", "stop emails", "unsubscribe"),
    # One-time or signed links.
    ("https://example.org/reset-password/abc", "Reset", "sensitive_link"),
    ("https://example.org/auth/magic-link?x=1", "Sign in", "sensitive_link"),
    ("https://example.org/login?token=abc123", "Sign in", "sensitive_link"),
    ("https://example.org/file?X-Amz-Signature=deadbeef", "Download", "sensitive_link"),
    ("https://example.org/file?sig=abc", "Download", "sensitive_link"),
    ("https://example.org/join?ref=" + LONG_VALUE, "Join", "sensitive_link"),
    (
        "https://example.org/v?d=eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.c2ln",
        "View",
        "sensitive_link",
    ),
    ("https://example.org/invite/abc123", "Accept invite", "sensitive_link"),
]


@pytest.mark.parametrize(("url", "text"), ELIGIBLE)
def test_eligible_links(url, text):
    assert link_rejection(url, text) is None


@pytest.mark.parametrize(("url", "text", "reason"), REJECTED)
def test_rejected_links(url, text, reason):
    assert link_rejection(url, text) == reason


def test_plain_sentence_text_is_not_mistaken_for_a_url():
    assert link_rejection("https://example.org/a", "Read more at our site.") is None
    assert link_rejection("https://example.org/a", "v2.0 release notes") is None
