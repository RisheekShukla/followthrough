"""List the people who asked to join the beta, or remove one on request.

docker compose run --rm backend python -m scripts.beta_signups
docker compose run --rm backend python -m scripts.beta_signups --remove someone@example.com
"""

import argparse

from sqlalchemy import delete, select

from app.core.db import SessionLocal
from app.models import BetaSignup


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--remove", metavar="EMAIL")
    args = parser.parse_args()
    with SessionLocal() as db:
        if args.remove:
            result = db.execute(delete(BetaSignup).where(BetaSignup.email == args.remove.lower()))
            db.commit()
            print(f"removed {result.rowcount}")
            return
        rows = db.scalars(select(BetaSignup).order_by(BetaSignup.created_at)).all()
        for row in rows:
            print(
                f"{row.created_at:%Y-%m-%d}\t{row.email}\t{row.company or '-'}\t{row.role or '-'}"
            )
        print(f"{len(rows)} sign-ups")


if __name__ == "__main__":
    main()
