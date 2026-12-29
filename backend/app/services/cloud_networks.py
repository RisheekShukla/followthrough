"""Is an address inside a big cloud provider's data centres?

People read email on home, office and mobile networks. A click arriving from Amazon, Google
or Microsoft cloud ranges is nearly always a security service that opens links in a real
browser to test them, which no header check can tell from a person.

The list is a generated file (scripts/update_cloud_networks.py), read once on first use.
"""

import ipaddress
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "cloud_networks.txt"


@lru_cache
def _ranges() -> dict[int, tuple[list[int], list[int]]]:
    """Per IP version: sorted range starts and their matching ends, as integers."""
    found: dict[int, list[tuple[int, int]]] = {4: [], 6: []}
    for line in DATA.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        network = ipaddress.ip_network(line)
        found[network.version].append(
            (int(network.network_address), int(network.broadcast_address))
        )
    result = {}
    for version, pairs in found.items():
        pairs.sort()
        result[version] = ([start for start, _ in pairs], [end for _, end in pairs])
    return result


def is_cloud_address(client_ip: str | None) -> bool:
    if not client_ip:
        return False
    try:
        address = ipaddress.ip_address(client_ip)
    except ValueError:
        return False
    if address.version == 6 and address.ipv4_mapped:
        address = address.ipv4_mapped
    starts, ends = _ranges()[address.version]
    # The sources overlap, so the nearest few ranges that start at or before the address
    # are checked, not only the last one.
    value = int(address)
    index = bisect_right(starts, value)
    return any(ends[i] >= value for i in range(max(0, index - 8), index))
