
"""allow status media captions

Revision ID: 1f2c2915dc96
Revises: 35916e661600
"""

from typing import Sequence, Union

from alembic import op


revision: str = "1f2c2915dc96"
down_revision: Union[str, Sequence[str], None] = "35916e661600"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint(
        "check_status_updates_content",
        "status_updates",
        type_="check",
    )

    op.create_check_constraint(
        "check_status_updates_content",
        "status_updates",
        """
        (
            media_type = 'text'
            AND content IS NOT NULL
            AND length(trim(content)) > 0
            AND length(content) <= 700
            AND attachment_id IS NULL
            AND storage_key IS NULL
            AND mime_type IS NULL
            AND size_bytes IS NULL
        )
        OR
        (
            media_type IN ('image', 'video')
            AND attachment_id IS NOT NULL
            AND storage_key IS NOT NULL
            AND mime_type IS NOT NULL
            AND size_bytes IS NOT NULL
            AND size_bytes > 0
            AND (
                content IS NULL
                OR (
                    length(trim(content)) > 0
                    AND length(content) <= 700
                )
            )
        )
        """,
    )


def downgrade() -> None:
    op.drop_constraint(
        "check_status_updates_content",
        "status_updates",
        type_="check",
    )

    op.create_check_constraint(
        "check_status_updates_content",
        "status_updates",
        """
        (
            media_type = 'text'
            AND content IS NOT NULL
            AND length(trim(content)) > 0
            AND attachment_id IS NULL
            AND storage_key IS NULL
            AND mime_type IS NULL
            AND size_bytes IS NULL
        )
        OR
        (
            media_type IN ('image', 'video')
            AND attachment_id IS NOT NULL
            AND content IS NULL
            AND storage_key IS NOT NULL
            AND mime_type IS NOT NULL
            AND size_bytes IS NOT NULL
            AND size_bytes > 0
        )
        """,
    )
