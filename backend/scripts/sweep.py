"""Run the housekeeping jobs once (for cron, when the in-process timer is turned off).

docker compose run --rm backend python -m scripts.sweep
"""

from app.services.maintenance import sweep

if __name__ == "__main__":
    print(sweep())
