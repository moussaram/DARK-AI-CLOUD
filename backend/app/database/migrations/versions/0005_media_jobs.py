"""Tâches asynchrones image/vidéo

Revision ID: 0005
Revises: 0004
"""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "media_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("generation_id", sa.Uuid(), nullable=False),
        sa.Column("model_slug", sa.String(64), nullable=False),
        sa.Column("category", sa.String(8), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("engine_job_id", sa.String(128), nullable=True),
        sa.Column("files", sa.JSON(), nullable=False),
        sa.Column("error_code", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('queued', 'running', 'completed', 'failed', 'cancelled')", name=op.f("ck_media_jobs_status_valid")),
        sa.CheckConstraint("category IN ('image', 'video')", name=op.f("ck_media_jobs_category_valid")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_media_jobs_user_id_users")),
        sa.ForeignKeyConstraint(["generation_id"], ["generations.id"], name=op.f("fk_media_jobs_generation_id_generations")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_media_jobs")),
        sa.UniqueConstraint("generation_id", name=op.f("uq_media_jobs_generation_id")),
    )
    op.create_index(op.f("ix_media_jobs_user_id"), "media_jobs", ["user_id"])
    op.create_index(op.f("ix_media_jobs_status"), "media_jobs", ["status"])


def downgrade() -> None:
    op.drop_table("media_jobs")
