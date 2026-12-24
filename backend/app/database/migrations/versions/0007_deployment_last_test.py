"""Résultat du dernier test d'inférence réel d'un modèle déployé

Revision ID: 0007
Revises: 0006
"""
import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("model_deployments", sa.Column("last_test", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("model_deployments", "last_test")
