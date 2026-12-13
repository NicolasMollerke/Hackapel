"""Tarefas do modelo em segundo plano (P3).

Revision ID: f9a3c5d7e204
Revises: e7b4d1a6c582
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f9a3c5d7e204"
down_revision: Union[str, Sequence[str], None] = "e7b4d1a6c582"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DATA = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "tarefas_modelo",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("situacao", sa.String(20), nullable=False),
        sa.Column("trava", sa.String(20), unique=True),
        sa.Column("passo", sa.Integer(), server_default="1", nullable=False),
        sa.Column("passos", sa.Integer(), nullable=False),
        sa.Column("descricao", sa.String(200), nullable=False),
        sa.Column("tentativa", sa.Integer(), server_default="1", nullable=False),
        sa.Column("mensagem", sa.Text()),
        sa.Column("pedida_por", sa.String(120), nullable=False),
        sa.Column("iniciada_em", DATA, server_default=sa.text("now()"), nullable=False),
        sa.Column("atualizada_em", DATA, server_default=sa.text("now()"), nullable=False),
        sa.Column("finalizada_em", DATA),
    )


def downgrade() -> None:
    op.drop_table("tarefas_modelo")
