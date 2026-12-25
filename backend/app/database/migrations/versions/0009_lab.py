"""Laboratoire : conversations, messages, tests de modèles

Revision ID: 0009
Revises: 0008
"""
import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "lab_conversations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("model_slug", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_lab_conversations_user_id", "lab_conversations", ["user_id"])
    op.create_index("ix_lab_conversations_updated_at", "lab_conversations", ["updated_at"])
    op.create_table(
        "lab_messages",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("conversation_id", sa.Uuid(), sa.ForeignKey("lab_conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(12), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("task", sa.String(24), nullable=False),
        sa.Column("model_slug", sa.String(64)),
        sa.Column("provider_slug", sa.String(40)),
        sa.Column("status", sa.String(8), nullable=False),
        sa.Column("duration_ms", sa.Integer()),
        sa.Column("prompt_tokens", sa.Integer()),
        sa.Column("completion_tokens", sa.Integer()),
        sa.Column("usage_estimated", sa.Boolean(), nullable=False),
        sa.Column("cost_micro", sa.Integer()),
        sa.Column("error_code", sa.String(64)),
        sa.Column("error_message", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_lab_messages_conversation_id", "lab_messages", ["conversation_id"])
    op.create_index("ix_lab_messages_created_at", "lab_messages", ["created_at"])
    op.create_table(
        "model_tests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("model_slug", sa.String(64), nullable=False),
        sa.Column("category", sa.String(16), nullable=False),
        sa.Column("provider_slug", sa.String(40)),
        sa.Column("task", sa.String(24), nullable=False),
        sa.Column("ok", sa.Boolean(), nullable=False),
        sa.Column("duration_ms", sa.Integer()),
        sa.Column("prompt_tokens", sa.Integer()),
        sa.Column("completion_tokens", sa.Integer()),
        sa.Column("output_excerpt", sa.Text()),
        sa.Column("error_code", sa.String(64)),
        sa.Column("error_message", sa.Text()),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_model_tests_model_slug", "model_tests", ["model_slug"])
    op.create_index("ix_model_tests_created_at", "model_tests", ["created_at"])


def downgrade() -> None:
    op.drop_table("model_tests")
    op.drop_table("lab_messages")
    op.drop_table("lab_conversations")
