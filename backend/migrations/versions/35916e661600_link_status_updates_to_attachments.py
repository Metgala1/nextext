
"""link status updates to attachments

Revision ID: 35916e661600
Revises: 947b30a5eecb
Create Date: 2026-12-26 17:12:03.824059
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "35916e661600"
down_revision: str | Sequence[str] | None = "947b30a5eecb"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "status_updates",
        sa.Column("attachment_id", sa.Uuid(), nullable=True),
    )

    op.create_unique_constraint(
        "uq_status_updates_attachment_id",
        "status_updates",
        ["attachment_id"],
    )

    op.create_foreign_key(
        "fk_status_updates_attachment_id_attachments",
        "status_updates",
        "attachments",
        ["attachment_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_status_updates_attachment_id_attachments",
        "status_updates",
        type_="foreignkey",
    )

    op.drop_constraint(
        "uq_status_updates_attachment_id",
        "status_updates",
        type_="unique",
    )

    op.drop_column("status_updates", "attachment_id")
