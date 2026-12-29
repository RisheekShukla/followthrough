"""account controls: tracking off switch and readable do-not-track addresses

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-29 08:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "workspaces", sa.Column("tracking_disabled_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("workspaces", sa.Column("tracking_disabled_reason", sa.String(), nullable=True))
    # The hash is what registration matches on; the encrypted copy lets the owner read their list.
    op.add_column("suppressions", sa.Column("address_encrypted", sa.LargeBinary(), nullable=True))


def downgrade() -> None:
    op.drop_column("suppressions", "address_encrypted")
    op.drop_column("workspaces", "tracking_disabled_reason")
    op.drop_column("workspaces", "tracking_disabled_at")
