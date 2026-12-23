"""Catalogue : fiches techniques par version de modèle

Revision ID: 0006
Revises: 0005
"""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "catalog_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(80), nullable=False),
        sa.Column("repo", sa.String(200), nullable=False),
        sa.Column("category", sa.String(8), nullable=False),
        sa.Column("family", sa.String(64), nullable=False),
        sa.Column("sync_status", sa.String(12), nullable=False),
        sa.Column("sync_error", sa.Text(), nullable=True),
        sa.Column("synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("datasheet", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("category IN ('text', 'code', 'image', 'video')", name=op.f("ck_catalog_entries_category_valid")),
        sa.CheckConstraint("sync_status IN ('pending', 'synced', 'not_found', 'error')", name=op.f("ck_catalog_entries_sync_status_valid")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_catalog_entries")),
        sa.UniqueConstraint("repo", name=op.f("uq_catalog_entries_repo")),
    )
    op.create_index(op.f("ix_catalog_entries_slug"), "catalog_entries", ["slug"], unique=True)
    op.create_index(op.f("ix_catalog_entries_category"), "catalog_entries", ["category"])
    op.create_index(op.f("ix_catalog_entries_sync_status"), "catalog_entries", ["sync_status"])


def downgrade() -> None:
    op.drop_table("catalog_entries")
