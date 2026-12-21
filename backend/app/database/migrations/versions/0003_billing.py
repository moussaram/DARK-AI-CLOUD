"""Facturation : portefeuilles, journal comptable, tarifs, générations, usage, paiements

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def _ts(name, nullable=False):
    return sa.Column(name, sa.DateTime(timezone=True), nullable=nullable)


def upgrade() -> None:
    op.create_table(
        "wallets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("balance_micro", sa.BigInteger(), nullable=False),
        sa.Column("reserved_micro", sa.BigInteger(), nullable=False),
        _ts("created_at"), _ts("updated_at"),
        sa.CheckConstraint("balance_micro >= 0", name=op.f("ck_wallets_balance_non_negative")),
        sa.CheckConstraint("reserved_micro >= 0", name=op.f("ck_wallets_reserved_non_negative")),
        sa.CheckConstraint("reserved_micro <= balance_micro", name=op.f("ck_wallets_reserved_within_balance")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_wallets_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_wallets")),
        sa.UniqueConstraint("user_id", name=op.f("uq_wallets_user_id")),
    )
    op.create_table(
        "wallet_ledger",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("wallet_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("entry_type", sa.String(12), nullable=False),
        sa.Column("amount_micro", sa.BigInteger(), nullable=False),
        sa.Column("balance_after_micro", sa.BigInteger(), nullable=False),
        sa.Column("reserved_after_micro", sa.BigInteger(), nullable=False),
        sa.Column("reference_type", sa.String(16), nullable=True),
        sa.Column("reference_id", sa.String(64), nullable=True),
        sa.Column("idempotency_key", sa.String(100), nullable=True),
        sa.Column("description", sa.String(200), nullable=False),
        _ts("created_at"),
        sa.CheckConstraint("entry_type IN ('credit', 'reserve', 'release', 'debit', 'refund')", name=op.f("ck_wallet_ledger_entry_type_valid")),
        sa.CheckConstraint("amount_micro > 0", name=op.f("ck_wallet_ledger_amount_positive")),
        sa.ForeignKeyConstraint(["wallet_id"], ["wallets.id"], name=op.f("fk_wallet_ledger_wallet_id_wallets")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_wallet_ledger_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_wallet_ledger")),
        sa.UniqueConstraint("idempotency_key", name=op.f("uq_wallet_ledger_idempotency_key")),
    )
    op.create_index(op.f("ix_wallet_ledger_wallet_id"), "wallet_ledger", ["wallet_id"])
    op.create_index(op.f("ix_wallet_ledger_user_id"), "wallet_ledger", ["user_id"])
    op.create_index(op.f("ix_wallet_ledger_created_at"), "wallet_ledger", ["created_at"])

    op.create_table(
        "pricing_rules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("model_id", sa.Uuid(), nullable=False),
        sa.Column("input_per_1k_micro", sa.BigInteger(), nullable=True),
        sa.Column("output_per_1k_micro", sa.BigInteger(), nullable=True),
        sa.Column("per_image_micro", sa.BigInteger(), nullable=True),
        sa.Column("per_video_micro", sa.BigInteger(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        _ts("updated_at"),
        sa.CheckConstraint(
            "(input_per_1k_micro IS NULL OR input_per_1k_micro >= 0) AND "
            "(output_per_1k_micro IS NULL OR output_per_1k_micro >= 0) AND "
            "(per_image_micro IS NULL OR per_image_micro >= 0) AND "
            "(per_video_micro IS NULL OR per_video_micro >= 0)",
            name=op.f("ck_pricing_rules_non_negative")),
        sa.ForeignKeyConstraint(["model_id"], ["models.id"], name=op.f("fk_pricing_rules_model_id_models"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pricing_rules")),
        sa.UniqueConstraint("model_id", name=op.f("uq_pricing_rules_model_id")),
    )

    op.create_table(
        "generations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("api_key_id", sa.Uuid(), nullable=True),
        sa.Column("model_id", sa.Uuid(), nullable=True),
        sa.Column("model_slug", sa.String(64), nullable=False),
        sa.Column("category", sa.String(16), nullable=False),
        sa.Column("request_id", sa.String(40), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("is_stream", sa.Boolean(), nullable=False),
        sa.Column("reserved_micro", sa.BigInteger(), nullable=False),
        sa.Column("cost_micro", sa.BigInteger(), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), nullable=True),
        sa.Column("completion_tokens", sa.Integer(), nullable=True),
        sa.Column("usage_estimated", sa.Boolean(), nullable=False),
        sa.Column("error_code", sa.String(64), nullable=True),
        sa.Column("idempotency_key", sa.String(100), nullable=True),
        _ts("created_at"), _ts("completed_at", nullable=True),
        sa.CheckConstraint("status IN ('running', 'completed', 'failed')", name=op.f("ck_generations_status_valid")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_generations_user_id_users")),
        sa.ForeignKeyConstraint(["api_key_id"], ["api_keys.id"], name=op.f("fk_generations_api_key_id_api_keys"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["model_id"], ["models.id"], name=op.f("fk_generations_model_id_models"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_generations")),
        sa.UniqueConstraint("user_id", "idempotency_key", name=op.f("uq_generations_user_id")),
    )
    op.create_index(op.f("ix_generations_user_id"), "generations", ["user_id"])
    op.create_index(op.f("ix_generations_status"), "generations", ["status"])
    op.create_index(op.f("ix_generations_created_at"), "generations", ["created_at"])

    op.create_table(
        "usage_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("generation_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("model_slug", sa.String(64), nullable=False),
        sa.Column("category", sa.String(16), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False),
        sa.Column("completion_tokens", sa.Integer(), nullable=False),
        sa.Column("input_price_per_1k_micro", sa.BigInteger(), nullable=False),
        sa.Column("output_price_per_1k_micro", sa.BigInteger(), nullable=False),
        sa.Column("cost_micro", sa.BigInteger(), nullable=False),
        sa.Column("uncollected_micro", sa.BigInteger(), nullable=False),
        _ts("created_at"),
        sa.ForeignKeyConstraint(["generation_id"], ["generations.id"], name=op.f("fk_usage_records_generation_id_generations")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_usage_records_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_usage_records")),
        sa.UniqueConstraint("generation_id", name=op.f("uq_usage_records_generation_id")),
    )
    op.create_index(op.f("ix_usage_records_user_id"), "usage_records", ["user_id"])
    op.create_index(op.f("ix_usage_records_created_at"), "usage_records", ["created_at"])

    op.create_table(
        "payments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("provider_ref", sa.String(128), nullable=False),
        sa.Column("amount_micro", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        _ts("created_at"), _ts("updated_at"),
        sa.CheckConstraint("status IN ('pending', 'succeeded', 'failed', 'refunded')", name=op.f("ck_payments_status_valid")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_payments_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payments")),
        sa.UniqueConstraint("provider", "provider_ref", name=op.f("uq_payments_provider")),
    )
    op.create_index(op.f("ix_payments_user_id"), "payments", ["user_id"])


def downgrade() -> None:
    for table in ["payments", "usage_records", "generations", "pricing_rules", "wallet_ledger", "wallets"]:
        op.drop_table(table)
