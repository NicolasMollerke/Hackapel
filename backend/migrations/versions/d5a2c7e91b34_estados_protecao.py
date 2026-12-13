"""Monitoramento dos diques (P1): estado informado, com fonte, autoria e validade.

Revision ID: d5a2c7e91b34
Revises: c3e8a1f0b2d4
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d5a2c7e91b34"
down_revision: Union[str, Sequence[str], None] = "c3e8a1f0b2d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DATA = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "estados_protecao",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("diques", sa.String(20), nullable=False),
        sa.Column("bombas_fracao", sa.Numeric(4, 3)),
        sa.Column("fonte", sa.String(200), nullable=False),
        sa.Column("registrado_em", DATA, nullable=False),
        sa.Column("validade_h", sa.Integer(), nullable=False),
        sa.Column("observacoes", sa.Text()),
        sa.Column("simulado", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("agente_id", sa.Integer(),
                  sa.ForeignKey("agentes.id", name="fk_estados_protecao_agente_id_agentes")),
        sa.Column("agente_nome", sa.String(120), nullable=False),
        sa.Column("criado_em", DATA, server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_estados_protecao_registrado_em", "estados_protecao", ["registrado_em"])


def downgrade() -> None:
    op.drop_table("estados_protecao")
