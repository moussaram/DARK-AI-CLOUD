"""Registre des modèles : moteurs, modèles, versions, fichiers

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

CATEGORIES = "'text', 'code', 'image', 'video'"
STATUSES = "'registered', 'verifying', 'downloading', 'installed', 'deploying', 'available', 'stopped', 'failed'"


def upgrade() -> None:
    op.create_table(
        "engines",
        sa.Column("key", sa.String(32), nullable=False),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("categories", sa.JSON(), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_engines")),
    )
    op.create_table(
        "models",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(64), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(16), nullable=False),
        sa.Column("engine_key", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("is_public", sa.Boolean(), nullable=False),
        sa.Column("source_provider", sa.String(16), nullable=False),
        sa.Column("source_repo", sa.String(200), nullable=True),
        sa.Column("license_name", sa.String(120), nullable=True),
        sa.Column("license_url", sa.String(300), nullable=True),
        sa.Column("license_commercial_use", sa.String(8), nullable=False),
        sa.Column("provenance_notes", sa.Text(), nullable=False),
        sa.Column("capabilities", sa.JSON(), nullable=False),
        sa.Column("features", sa.JSON(), nullable=False),
        sa.Column("use_cases", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(f"category IN ({CATEGORIES})", name=op.f("ck_models_category_valid")),
        sa.CheckConstraint(f"status IN ({STATUSES})", name=op.f("ck_models_status_valid")),
        sa.CheckConstraint("license_commercial_use IN ('yes', 'no', 'unknown')", name=op.f("ck_models_license_commercial_valid")),
        sa.CheckConstraint("source_provider IN ('huggingface', 'ollama', 'local')", name=op.f("ck_models_provider_valid")),
        sa.ForeignKeyConstraint(["engine_key"], ["engines.key"], name=op.f("fk_models_engine_key_engines")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_models")),
    )
    op.create_index(op.f("ix_models_slug"), "models", ["slug"], unique=True)
    op.create_index(op.f("ix_models_category"), "models", ["category"])
    op.create_index(op.f("ix_models_status"), "models", ["status"])

    op.create_table(
        "model_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("model_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.String(64), nullable=False),
        sa.Column("revision", sa.String(64), nullable=True),
        sa.Column("quantization", sa.String(32), nullable=True),
        sa.Column("parameters_billion", sa.Float(), nullable=True),
        sa.Column("context_length", sa.Integer(), nullable=True),
        sa.Column("min_ram_gb", sa.Float(), nullable=True),
        sa.Column("min_vram_gb", sa.Float(), nullable=True),
        sa.Column("disk_size_gb", sa.Float(), nullable=True),
        sa.Column("requires_gpu", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["model_id"], ["models.id"], name=op.f("fk_model_versions_model_id_models"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_model_versions")),
        sa.UniqueConstraint("model_id", "version", name=op.f("uq_model_versions_model_id")),
    )
    op.create_index(op.f("ix_model_versions_model_id"), "model_versions", ["model_id"])

    op.create_table(
        "model_files",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("version_id", sa.Uuid(), nullable=False),
        sa.Column("path", sa.String(300), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("sha256", sa.String(64), nullable=True),
        sa.Column("file_format", sa.String(16), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["version_id"], ["model_versions.id"], name=op.f("fk_model_files_version_id_model_versions"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_model_files")),
        sa.UniqueConstraint("version_id", "path", name=op.f("uq_model_files_version_id")),
    )
    op.create_index(op.f("ix_model_files_version_id"), "model_files", ["version_id"])


def downgrade() -> None:
    op.drop_table("model_files")
    op.drop_table("model_versions")
    op.drop_table("models")
    op.drop_table("engines")
