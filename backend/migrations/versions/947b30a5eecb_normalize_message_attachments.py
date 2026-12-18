
"""normalize message attachments

Revision ID: 947b30a5eecb
Revises: 5d1d6bac007d
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "947b30a5eecb"
down_revision: str | Sequence[str] | None = "5d1d6bac007d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Create the new attachment objects table.
    op.create_table(
        "attachments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "storage_provider",
            sa.String(length=30),
            server_default="supabase",
            nullable=False,
        ),
        sa.Column("bucket", sa.String(length=100), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=127), nullable=False),
        sa.Column("media_type", sa.String(length=20), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="pending",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "media_type IN ('image', 'video', 'audio', 'document')",
            name="check_attachments_media_type",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'ready', 'failed')",
            name="check_attachments_status",
        ),
        sa.CheckConstraint(
            "(width IS NULL OR width > 0) AND "
            "(height IS NULL OR height > 0)",
            name="check_attachments_dimensions_positive",
        ),
        sa.CheckConstraint(
            "duration_seconds IS NULL OR duration_seconds > 0",
            name="check_attachments_duration_positive",
        ),
        sa.CheckConstraint(
            "size_bytes > 0",
            name="check_attachments_size_positive",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by_user_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "storage_provider",
            "bucket",
            "storage_key",
            name="uq_attachments_storage_location",
        ),
    )

    op.create_index(
        "ix_attachments_uploaded_by_user_id",
        "attachments",
        ["uploaded_by_user_id"],
        unique=False,
    )

    # 2. Add attachment_id as nullable during the transition.
    op.add_column(
        "message_attachments",
        sa.Column("attachment_id", sa.Uuid(), nullable=True),
    )

    op.add_column(
        "message_attachments",
        sa.Column(
            "position",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
    )

    # 3. Copy existing attachment metadata.
    connection = op.get_bind()
    
    orphan_count = connection.execute(
        sa.text(
            """
            SELECT COUNT(*)
            FROM message_attachments ma
            LEFT JOIN messages m ON m.id = ma.message_id
            WHERE m.id IS NULL
            """
        )
    ).scalar_one()

    if orphan_count > 0:
        raise RuntimeError(
            f"Cannot migrate: found {orphan_count} attachment "
            "records without a matching message."
        )

    connection.execute(
        sa.text(
            """
            INSERT INTO attachments (
                id,
                uploaded_by_user_id,
                storage_provider,
                bucket,
                storage_key,
                file_name,
                mime_type,
                media_type,
                size_bytes,
                width,
                height,
                duration_seconds,
                status,
                created_at,
                uploaded_at
            )
            SELECT
                ma.id,
                m.sender_id,
                'supabase',
                'nextext-media',
                ma.storage_key,
                ma.file_name,
                ma.mime_type,
                ma.media_type,
                ma.size_bytes,
                ma.width,
                ma.height,
                ma.duration_seconds,
                'ready',
                ma.created_at,
                ma.created_at
            FROM message_attachments AS ma
            JOIN messages AS m ON m.id = ma.message_id
            """
        )
    )

    # 4. Link each original message attachment to its new object.
    connection.execute(
        sa.text(
            """
            UPDATE message_attachments
            SET attachment_id = id
            """
        )
    )

    # 5. Make the association mandatory.
    op.alter_column(
        "message_attachments",
        "attachment_id",
        existing_type=sa.Uuid(),
        nullable=False,
    )

    op.create_foreign_key(
        "fk_message_attachments_attachment_id_attachments",
        "message_attachments",
        "attachments",
        ["attachment_id"],
        ["id"],
        ondelete="CASCADE",
    )

    # 6. Replace the old storage-key uniqueness rule.
    op.drop_constraint(
        "uq_message_attachments_storage_key",
        "message_attachments",
        type_="unique",
    )

    op.create_unique_constraint(
        "uq_message_attachments_message_attachment",
        "message_attachments",
        ["message_id", "attachment_id"],
    )

    op.create_index(
        "ix_message_attachments_attachment_id",
        "message_attachments",
        ["attachment_id"],
        unique=False,
    )

    # 7. Remove metadata that now belongs to attachments.
    for column in (
        "file_name",
        "storage_key",
        "mime_type",
        "media_type",
        "size_bytes",
        "width",
        "height",
        "duration_seconds",
    ):
        op.drop_column("message_attachments", column)


def downgrade() -> None:
    connection = op.get_bind()

    # A shared attachment cannot be represented faithfully in
    # the old schema, which required unique storage_key values.
    shared = connection.execute(
        sa.text(
            """
            SELECT attachment_id
            FROM message_attachments
            GROUP BY attachment_id
            HAVING COUNT(*) > 1
            LIMIT 1
            """
        )
    ).first()

    if shared is not None:
        raise RuntimeError(
            "Cannot downgrade: at least one attachment is linked "
            "to multiple messages."
        )

    # Restore the old metadata columns.
    op.add_column(
        "message_attachments",
        sa.Column("file_name", sa.String(255), nullable=True),
    )
    op.add_column(
        "message_attachments",
        sa.Column("storage_key", sa.String(512), nullable=True),
    )
    op.add_column(
        "message_attachments",
        sa.Column("mime_type", sa.String(127), nullable=True),
    )
    op.add_column(
        "message_attachments",
        sa.Column("media_type", sa.String(20), nullable=True),
    )
    op.add_column(
        "message_attachments",
        sa.Column("size_bytes", sa.BigInteger(), nullable=True),
    )
    op.add_column(
        "message_attachments",
        sa.Column("width", sa.Integer(), nullable=True),
    )
    op.add_column(
        "message_attachments",
        sa.Column("height", sa.Integer(), nullable=True),
    )
    op.add_column(
        "message_attachments",
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
    )

    # Restore metadata from the new attachment objects.
    connection.execute(
        sa.text(
            """
            UPDATE message_attachments AS ma
            SET
                file_name = a.file_name,
                storage_key = a.storage_key,
                mime_type = a.mime_type,
                media_type = a.media_type,
                size_bytes = a.size_bytes,
                width = a.width,
                height = a.height,
                duration_seconds = a.duration_seconds
            FROM attachments AS a
            WHERE a.id = ma.attachment_id
            """
        )
    )

    # Ensure rollback cannot silently discard metadata.
    connection.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1
                    FROM message_attachments
                    WHERE file_name IS NULL
                       OR storage_key IS NULL
                       OR mime_type IS NULL
                       OR media_type IS NULL
                       OR size_bytes IS NULL
                ) THEN
                    RAISE EXCEPTION
                        'Cannot downgrade: attachment metadata is missing.';
                END IF;
            END $$;
            """
        )
    )

    for column in (
        "file_name",
        "storage_key",
        "mime_type",
        "media_type",
        "size_bytes",
    ):
        op.alter_column(
            "message_attachments",
            column,
            existing_type=(
                sa.String(length=255)
                if column == "file_name"
                else sa.String(length=512)
                if column == "storage_key"
                else sa.String(length=127)
                if column == "mime_type"
                else sa.String(length=20)
                if column == "media_type"
                else sa.BigInteger()
            ),
            nullable=False,
        )

    # Remove the new association constraint and index.
    op.drop_constraint(
        "uq_message_attachments_message_attachment",
        "message_attachments",
        type_="unique",
    )
    op.drop_constraint(
        "fk_message_attachments_attachment_id_attachments",
        "message_attachments",
        type_="foreignkey",
    )
    op.drop_index(
        "ix_message_attachments_attachment_id",
        table_name="message_attachments",
    )

    # Restore the original storage-key uniqueness.
    op.create_unique_constraint(
        "uq_message_attachments_storage_key",
        "message_attachments",
        ["storage_key"],
    )

    op.drop_column("message_attachments", "position")
    op.drop_column("message_attachments", "attachment_id")

    op.drop_index(
        "ix_attachments_uploaded_by_user_id",
        table_name="attachments",
    )
    op.drop_table("attachments")

