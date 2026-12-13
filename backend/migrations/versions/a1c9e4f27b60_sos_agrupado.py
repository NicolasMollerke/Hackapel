"""SOS agrupado por aparelho: toques, histórico, marcas e as chaves de cada pedido (fase 9).

Revision ID: a1c9e4f27b60
Revises: f9a3c5d7e204
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a1c9e4f27b60"
down_revision: Union[str, Sequence[str], None] = "f9a3c5d7e204"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DATA = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.add_column("ocorrencias", sa.Column("aparelho", sa.String(64)))
    op.add_column("ocorrencias", sa.Column("toques", sa.Integer(), server_default=sa.text("1")))
    op.add_column("ocorrencias", sa.Column("ultima_em", DATA))
    op.add_column("ocorrencias", sa.Column("historico", postgresql.JSONB()))
    op.add_column("ocorrencias", sa.Column("marcas", postgresql.JSONB()))
    op.create_index("ix_ocorrencias_aparelho", "ocorrencias", ["aparelho"])
    op.create_table(
        "ocorrencias_chaves",
        sa.Column("chave", sa.String(64), primary_key=True),
        sa.Column("ocorrencia_id", sa.Integer(),
                  sa.ForeignKey("ocorrencias.id", name="fk_ocorrencias_chaves_ocorrencia_id_ocorrencias"), nullable=False),
        sa.Column("toques", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("criada_em", DATA, server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_ocorrencias_chaves_ocorrencia_id", "ocorrencias_chaves", ["ocorrencia_id"])
    # As chaves dos pedidos que já existem, para o acompanhamento achar todos pelo mesmo caminho.
    op.execute("INSERT INTO ocorrencias_chaves (chave, ocorrencia_id, toques, criada_em) "
               "SELECT chave_cliente, id, 1, recebida_em FROM ocorrencias")


def downgrade() -> None:
    op.drop_index("ix_ocorrencias_chaves_ocorrencia_id", table_name="ocorrencias_chaves")
    op.drop_table("ocorrencias_chaves")
    op.drop_index("ix_ocorrencias_aparelho", table_name="ocorrencias")
    for coluna in ("marcas", "historico", "ultima_em", "toques", "aparelho"):
        op.drop_column("ocorrencias", coluna)
