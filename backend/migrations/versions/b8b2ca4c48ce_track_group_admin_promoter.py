"""track group admin promoter

Revision ID: b8b2ca4c48ce
Revises: dfecc64b5833
Create Date: 2026-12-11 14:29:15.616411

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b8b2ca4c48ce'
down_revision: Union[str, Sequence[str], None] = 'dfecc64b5833'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "conversation_members",
        sa.Column("promoted_by_id", sa.Uuid(), nullable=True),
    )

    op.create_foreign_key(
        "fk_conversation_members_promoted_by_id_users",
        "conversation_members",
        "users",
        ["promoted_by_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_conversation_members_promoted_by_id_users",
        "conversation_members",
        type_="foreignkey",
    )

    op.drop_column("conversation_members", "promoted_by_id")