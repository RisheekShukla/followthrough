"""Coarse location of recipient activity: country and region, never the address itself.

Honesty rule: a location is recorded only when the request came from the recipient's own
device. Gmail and Yahoo fetch images through their own servers, so for those opens the
address belongs to the mail provider, not the reader, and no location is kept. In practice
that means link clicks, plus the few opens a mail program loads directly.

The lookup uses a local file (DB-IP City Lite, CC BY 4.0, fetched by
`python -m scripts.update_geoip`). Nothing is sent to an outside service. If the file is
missing, activity is recorded as usual, just without a location.
"""

import ipaddress
import logging
from collections.abc import Callable
from pathlib import Path

from app.core.config import get_settings
from app.services.classification import OBSERVED

logger = logging.getLogger(__name__)

# Opens that count, but whose address is the mail provider's server.
HIDDEN_BY_PROVIDER = frozenset({"gmail_image_proxy", "yahoo_image_proxy"})

Lookup = Callable[[str], dict | None]
_lookup: Lookup | None = None
_loaded = False


def _open_database() -> Lookup | None:
    path = Path(get_settings().geoip_db_path)
    if not path.is_file():
        logger.info("geo: no location file at %s; locations are not recorded", path)
        return None
    import maxminddb

    reader = maxminddb.open_database(str(path))
    return reader.get


def _get_lookup() -> Lookup | None:
    global _lookup, _loaded
    if not _loaded:
        try:
            _lookup = _open_database()
        except Exception:
            logger.exception("geo: could not open the location file")
            _lookup = None
        _loaded = True
    return _lookup


def set_lookup(lookup: Lookup | None) -> None:
    """Replace the lookup (tests), or pass None to load the file again on next use."""
    global _lookup, _loaded
    _lookup, _loaded = lookup, lookup is not None


def _name(names: object) -> str | None:
    if isinstance(names, dict):
        value = names.get("en")
        if isinstance(value, str) and value.strip():
            return value.strip()[:80]
    return None


def locate(client_ip: str | None) -> str | None:
    """'IN/Maharashtra', or just 'IN' when the region is unknown. None when it cannot be told."""
    if not client_ip:
        return None
    try:
        address = ipaddress.ip_address(client_ip)
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    if not address.is_global:
        return None
    lookup = _get_lookup()
    if lookup is None:
        return None
    try:
        record = lookup(str(address))
    except Exception:
        logger.exception("geo: lookup failed")
        return None
    if not isinstance(record, dict):
        return None
    country = (record.get("country") or {}).get("iso_code")
    if not isinstance(country, str) or len(country) != 2 or not country.isalpha():
        return None
    subdivisions = record.get("subdivisions") or []
    region = _name(subdivisions[0].get("names")) if subdivisions else None
    region = region.replace("/", "-") if region else None
    return f"{country.upper()}/{region}" if region else country.upper()


def region_for(client_ip: str | None, classification: str, reason: str | None) -> str | None:
    """The location to store with an event, following the honesty rule above."""
    if classification != OBSERVED or reason in HIDDEN_BY_PROVIDER:
        return None
    return locate(client_ip)


def split(coarse_region: str) -> tuple[str, str | None]:
    country, _, region = coarse_region.partition("/")
    return country, region or None
