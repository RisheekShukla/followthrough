"""Download the location file used for coarse recipient locations (country and region).

    docker compose run --rm backend python -m scripts.update_geoip

Source: DB-IP City Lite (https://db-ip.com/db/download/ip-to-city-lite), free under
CC BY 4.0, which asks for the credit shown on the dashboard and the privacy page. A new
file is published every month; run this monthly to keep locations accurate. Restart the
API afterwards so it opens the new file.
"""

import gzip
import shutil
import sys
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

from app.core.config import get_settings

URL = "https://download.db-ip.com/free/dbip-city-lite-{month}.mmdb.gz"


def _months() -> list[str]:
    today = datetime.now(UTC).date().replace(day=1)
    previous = (today - timedelta(days=1)).replace(day=1)
    return [today.strftime("%Y-%m"), previous.strftime("%Y-%m")]


def main() -> int:
    target = Path(get_settings().geoip_db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    for month in _months():
        url = URL.format(month=month)
        with httpx.stream("GET", url, timeout=120, follow_redirects=True) as response:
            if response.status_code != 200:
                print(f"{month}: not available ({response.status_code})")
                continue
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as packed:
                for chunk in response.iter_bytes(1 << 20):
                    packed.write(chunk)
        unpacked = Path(f"{packed.name}.mmdb")
        with gzip.open(packed.name, "rb") as source, open(unpacked, "wb") as out:
            shutil.copyfileobj(source, out)
        Path(packed.name).unlink()
        unpacked.replace(target)
        print(f"{month}: saved {target} ({target.stat().st_size / 1e6:.0f} MB)")
        return 0
    print("no file could be downloaded", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
