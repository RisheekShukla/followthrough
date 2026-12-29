import pytest

from app.services.classification import RequestSignals, classify_click, classify_open

CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36"
)
GMAIL_PROXY = (
    "Mozilla/5.0 (Windows NT 5.1; rv:11.0) Gecko Firefox/11.0 (via ggpht.com GoogleImageProxy)"
)
OUTLOOK_DESKTOP = (
    "Mozilla/4.0 (compatible; MSIE 7.0; Windows NT 10.0; Microsoft Outlook 16.0.17328; ms-office)"
)

OPEN_FIXTURES = [
    # name, signals, expected label, expected reason
    ("gmail proxy", RequestSignals(user_agent=GMAIL_PROXY), "observed", "gmail_image_proxy"),
    (
        "yahoo proxy",
        RequestSignals(user_agent="YahooMailProxy; https://help.yahoo.com/kb/yahoo-mail-proxy"),
        "observed",
        "yahoo_image_proxy",
    ),
    ("outlook desktop", RequestSignals(user_agent=OUTLOOK_DESKTOP), "observed", "outlook_client"),
    ("webmail in a browser", RequestSignals(user_agent=CHROME), "observed", "mail_client_fetch"),
    (
        "apple mpp by agent",
        RequestSignals(user_agent="Mozilla/5.0"),
        "likely_automated",
        "apple_mail_privacy_protection",
    ),
    (
        "apple mpp by network",
        RequestSignals(user_agent=CHROME, client_ip="17.58.100.20"),
        "likely_automated",
        "apple_mail_privacy_protection",
    ),
    ("no agent", RequestSignals(user_agent=""), "likely_automated", "missing_user_agent"),
    (
        "security gateway",
        RequestSignals(user_agent="Barracuda Sentinel (EE)"),
        "likely_automated",
        "automation_user_agent",
    ),
    (
        "script",
        RequestSignals(user_agent="python-requests/2.32.0"),
        "likely_automated",
        "automation_user_agent",
    ),
    (
        "prefetch header",
        RequestSignals(user_agent=CHROME, purpose="prefetch"),
        "likely_automated",
        "prefetch",
    ),
    (
        "open right after send",
        RequestSignals(user_agent=CHROME, seconds_since_sent=1.0),
        "uncertain",
        "soon_after_send",
    ),
    (
        "browser-like fetch after Gmail's Undo Send wait",
        RequestSignals(user_agent=CHROME, seconds_since_sent=12.5),
        "uncertain",
        "soon_after_send",
    ),
    (
        "Gmail proxy fetch inside the first minute",
        RequestSignals(user_agent=GMAIL_PROXY, seconds_since_sent=35.0),
        "uncertain",
        "soon_after_send",
    ),
    (
        "Gmail proxy fetch after the first minute",
        RequestSignals(user_agent=GMAIL_PROXY, seconds_since_sent=61.0),
        "observed",
        "gmail_image_proxy",
    ),
    (
        "unknown client",
        RequestSignals(user_agent="SomeMailApp/3.1"),
        "uncertain",
        "unrecognised_client",
    ),
    (
        "malformed ip is ignored",
        RequestSignals(user_agent=CHROME, client_ip="not-an-ip"),
        "observed",
        "mail_client_fetch",
    ),
]

NAVIGATION = {"sec_fetch_mode": "navigate", "sec_fetch_dest": "document", "sec_fetch_user": "?1"}

CLICK_FIXTURES = [
    (
        "real browser navigation",
        RequestSignals(user_agent=CHROME, seconds_since_sent=600, **NAVIGATION),
        "observed",
        "browser_navigation",
    ),
    (
        "real browser navigation from a home or office network",
        RequestSignals(
            user_agent=CHROME, client_ip="27.107.53.86", seconds_since_sent=600, **NAVIGATION
        ),
        "observed",
        "browser_navigation",
    ),
    (
        # Seen in a real test: Microsoft's mail security opened the link in a full browser,
        # 139 seconds after the send, from an Azure address.
        "full browser from a cloud data centre",
        RequestSignals(
            user_agent=CHROME, client_ip="74.224.61.11", seconds_since_sent=139, **NAVIGATION
        ),
        "uncertain",
        "cloud_network",
    ),
    (
        "same, arriving as an IPv4-mapped IPv6 address",
        RequestSignals(
            user_agent=CHROME, client_ip="::ffff:74.224.61.11", seconds_since_sent=139, **NAVIGATION
        ),
        "uncertain",
        "cloud_network",
    ),
    (
        "navigation with unknown send time",
        RequestSignals(user_agent=CHROME, **NAVIGATION),
        "observed",
        "browser_navigation",
    ),
    (
        "scanner detonation right after send",
        RequestSignals(user_agent=CHROME, seconds_since_sent=2, **NAVIGATION),
        "likely_automated",
        "too_soon_after_send",
    ),
    (
        "browser agent without fetch metadata",
        RequestSignals(user_agent=CHROME, seconds_since_sent=600),
        "uncertain",
        "no_navigation_metadata",
    ),
    (
        "browser agent fetching as a subresource",
        RequestSignals(user_agent=CHROME, sec_fetch_mode="no-cors", sec_fetch_dest="image"),
        "likely_automated",
        "not_a_navigation",
    ),
    (
        "url defense gateway",
        RequestSignals(user_agent="Mozilla/5.0 (compatible; Proofpoint URLDefense)"),
        "likely_automated",
        "automation_user_agent",
    ),
    (
        "crawler",
        RequestSignals(user_agent="Mozilla/5.0 (compatible; Googlebot/2.1)", **NAVIGATION),
        "likely_automated",
        "automation_user_agent",
    ),
    ("curl", RequestSignals(user_agent="curl/8.7.1"), "likely_automated", "automation_user_agent"),
    ("no agent", RequestSignals(), "likely_automated", "missing_user_agent"),
    (
        "prefetch",
        RequestSignals(user_agent=CHROME, purpose="prefetch;prerender", **NAVIGATION),
        "likely_automated",
        "prefetch",
    ),
    (
        "unknown app",
        RequestSignals(user_agent="CorpMailViewer/2.0"),
        "uncertain",
        "unrecognised_client",
    ),
]


@pytest.mark.parametrize(("name", "signals", "label", "reason"), OPEN_FIXTURES)
def test_open_classification(name, signals, label, reason):
    assert classify_open(signals) == (label, reason), name


@pytest.mark.parametrize(("name", "signals", "label", "reason"), CLICK_FIXTURES)
def test_click_classification(name, signals, label, reason):
    assert classify_click(signals) == (label, reason), name


def test_scanner_fixtures_are_never_labelled_human():
    """Beta criterion: scanner traffic must not be counted as a person."""
    scanners = [
        "Barracuda Sentinel (EE)",
        "Mozilla/5.0 (compatible; Proofpoint URLDefense)",
        "Mimecast-Url-Scanner",
        "Symantec Web Security",
        "python-httpx/0.27",
        "Go-http-client/2.0",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 HeadlessChrome/120.0 Safari/537.36",
        "Slackbot-LinkExpanding 1.0 (+https://api.slack.com/robots)",
        "",
    ]
    for agent in scanners:
        signals = RequestSignals(user_agent=agent, **NAVIGATION)
        assert classify_click(signals)[0] == "likely_automated", agent
        assert classify_open(signals)[0] == "likely_automated", agent


def test_cloud_address_lookup_handles_edges():
    from app.services.cloud_networks import _ranges, is_cloud_address

    assert not is_cloud_address(None)
    assert not is_cloud_address("")
    assert not is_cloud_address("not an address")
    assert not is_cloud_address("127.0.0.1")
    assert not is_cloud_address("::1")
    # Every range in the data file contains its own first and last address.
    for starts, ends in _ranges().values():
        assert len(starts) == len(ends) > 100
        assert starts == sorted(starts)
        assert all(start <= end for start, end in zip(starts, ends, strict=True))
