"""Request-time classification of open and click events.

The user agent, a few request headers and the client IP are examined in memory and discarded.
Only the resulting label and reason are stored (PRD section 2, data minimization).

Labels:
  observed          consistent with a person's mail client or browser
  likely_automated  consistent with a prefetcher, security scanner or script
  uncertain         not enough evidence either way

These are heuristics and will be tuned against beta data. They err towards `uncertain` and
`likely_automated`: a missed human signal is cheaper than a false "they read it".
"""

import ipaddress
import re
from dataclasses import dataclass

from app.services.cloud_networks import is_cloud_address

OBSERVED = "observed"
LIKELY_AUTOMATED = "likely_automated"
UNCERTAIN = "uncertain"
# Reason used with LIKELY_AUTOMATED when the open came from the sender's own screen. It is not
# automation, but it is equally "not the recipient" and is excluded from metrics the same way.
SENDER_VIEW = "sender_view"

# A click this soon after an observed send is almost always a scanner detonating the link.
CLICK_TOO_SOON_SECONDS = 10
# Google fetches the image by itself 2-3 seconds after a message really leaves, and Gmail holds
# a message for up to 30 seconds (Undo Send) after the click we record as "sent". An open inside
# this window may be real (recipient already in their inbox) but cannot be told apart.
OPEN_SOON_SECONDS = 60

_APPLE_NETWORK = ipaddress.ip_network("17.0.0.0/8")

_AUTOMATION_UA = re.compile(
    r"bot\b|crawler|spider|scanner|preview|monitor|headless|phantomjs|"
    r"curl/|wget/|python-requests|python-httpx|python-urllib|aiohttp|go-http-client|"
    r"java/|libwww|okhttp|node-fetch|axios|postman|"
    r"barracuda|proofpoint|urldefense|mimecast|symantec|forcepoint|fireeye|trend ?micro|"
    r"sophos|ironport|zscaler|cloudmark|safelinks|bitdefender|kaspersky|mcafee|fortinet",
    re.IGNORECASE,
)
_BROWSER_UA = re.compile(r"Mozilla/5\.0 \(.+\).*(AppleWebKit|Gecko|Trident)/", re.IGNORECASE)
_OUTLOOK_UA = re.compile(r"Microsoft Office|Microsoft Outlook|ms-office", re.IGNORECASE)


@dataclass(frozen=True)
class RequestSignals:
    user_agent: str = ""
    client_ip: str | None = None
    sec_fetch_mode: str | None = None
    sec_fetch_dest: str | None = None
    sec_fetch_user: str | None = None
    purpose: str | None = None  # Purpose / Sec-Purpose / X-Moz
    # Seconds since an *observed* send; None when unknown or the send was inferred.
    seconds_since_sent: float | None = None


def _is_apple_address(client_ip: str | None) -> bool:
    if not client_ip:
        return False
    try:
        return ipaddress.ip_address(client_ip) in _APPLE_NETWORK
    except ValueError:
        return False


def _common_automation(signals: RequestSignals) -> tuple[str, str] | None:
    agent = signals.user_agent.strip()
    if not agent:
        return LIKELY_AUTOMATED, "missing_user_agent"
    if signals.purpose and "prefetch" in signals.purpose.lower():
        return LIKELY_AUTOMATED, "prefetch"
    if _AUTOMATION_UA.search(agent):
        return LIKELY_AUTOMATED, "automation_user_agent"
    return None


def classify_open(signals: RequestSignals) -> tuple[str, str]:
    agent = signals.user_agent.strip()
    since = signals.seconds_since_sent
    soon = since is not None and since < OPEN_SOON_SECONDS

    # Mail proxies that fetch when the recipient actually opens the message.
    if "GoogleImageProxy" in agent:
        return (UNCERTAIN, "soon_after_send") if soon else (OBSERVED, "gmail_image_proxy")
    if "YahooMailProxy" in agent:
        return (UNCERTAIN, "soon_after_send") if soon else (OBSERVED, "yahoo_image_proxy")

    if automated := _common_automation(signals):
        return automated
    # Apple Mail Privacy Protection preloads images whether or not the message is read.
    if agent == "Mozilla/5.0" or _is_apple_address(signals.client_ip):
        return LIKELY_AUTOMATED, "apple_mail_privacy_protection"

    if soon:
        return UNCERTAIN, "soon_after_send"
    if _OUTLOOK_UA.search(agent):
        return OBSERVED, "outlook_client"
    if _BROWSER_UA.search(agent):
        return OBSERVED, "mail_client_fetch"
    return UNCERTAIN, "unrecognised_client"


def classify_click(signals: RequestSignals) -> tuple[str, str]:
    if automated := _common_automation(signals):
        return automated
    since = signals.seconds_since_sent
    if since is not None and since < CLICK_TOO_SOON_SECONDS:
        return LIKELY_AUTOMATED, "too_soon_after_send"
    # Mail security services open links in a real browser inside a cloud data centre, with
    # every header a person's browser would send. Only where it came from gives it away. It is
    # "uncertain", not "automated": a few people do browse through a cloud-hosted VPN or desktop.
    if is_cloud_address(signals.client_ip):
        return UNCERTAIN, "cloud_network"

    if not _BROWSER_UA.search(signals.user_agent):
        return UNCERTAIN, "unrecognised_client"
    # Modern browsers attach fetch metadata to a top-level navigation; scripts that only copy
    # a browser's user agent usually do not.
    mode = (signals.sec_fetch_mode or "").lower()
    dest = (signals.sec_fetch_dest or "").lower()
    if mode == "navigate" and dest in ("document", ""):
        return OBSERVED, "browser_navigation"
    if mode or dest:
        return LIKELY_AUTOMATED, "not_a_navigation"
    return UNCERTAIN, "no_navigation_metadata"
