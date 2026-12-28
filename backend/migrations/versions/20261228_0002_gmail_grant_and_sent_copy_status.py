"""gmail grant and sent copy status

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-28 06:09:22.209755
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "connected_accounts", sa.Column("refresh_token_encrypted", sa.LargeBinary(), nullable=True)
    )
    op.add_column("connected_accounts", sa.Column("granted_scopes", sa.String(), nullable=True))
    op.add_column(
        "connected_accounts",
        sa.Column("token_updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("messages", sa.Column("sent_copy_status", sa.String(), nullable=True))
    op.add_column("messages", sa.Column("sent_copy_detail", sa.String(), nullable=True))
    op.add_column("messages", sa.Column("clean_copy_provider_id", sa.String(), nullable=True))
    op.create_check_constraint(
        op.f("ck_messages_sent_copy_status"),
        "messages",
        "sent_copy_status IS NULL OR sent_copy_status IN "
        "('pending', 'inserted', 'cleaned', 'not_found', 'failed', 'skipped')",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_messages_sent_copy_status"), "messages", type_="check")
    op.drop_column("messages", "clean_copy_provider_id")
    op.drop_column("messages", "sent_copy_detail")
    op.drop_column("messages", "sent_copy_status")
    op.drop_column("connected_accounts", "token_updated_at")
    op.drop_column("connected_accounts", "granted_scopes")
    op.drop_column("connected_accounts", "refresh_token_encrypted")
