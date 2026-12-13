"""cria revisoes (decisão da Defesa Civil sobre cada previsão) e observacao em leituras_nivel

Revision ID: b7d41c2e9a03
Revises: 56880b0c9eeb
Create Date: 2026-12-12 23:00:00.000000

Escrita à mão. O upgrade só cria objetos novos (nada é apagado):
- tipo decisao_revisao (aprovar, ajustar, rejeitar);
- tabela revisoes: uma por previsão (índice único em previsao_id), sem CASCADE, para que
  uma previsão revisada não seja apagada sem querer;
- coluna opcional leituras_nivel.observacao (campo "observação" do formulário da régua).
Reutiliza o tipo cenario_dique (dbeb7fdafa19).

Downgrade: remove só o que esta revisão cria (as decisões registradas se perdem; o status
das previsões, que fica em previsoes.status, continua como está).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "b7d41c2e9a03"
down_revision: Union[str, Sequence[str], None] = "56880b0c9eeb"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

decisao_revisao = postgresql.ENUM(
    "aprovar", "ajustar", "rejeitar", name="decisao_revisao", create_type=False
)
cenario_dique = postgresql.ENUM(name="cenario_dique", create_type=False)  # já existe


def upgrade() -> None:
    decisao_revisao.create(op.get_bind(), checkfirst=False)

    op.create_table(
        "revisoes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("previsao_id", sa.Integer(), nullable=False),
        sa.Column("decisao", decisao_revisao, nullable=False),
        sa.Column("nivel_ajustado_m", sa.Numeric(precision=4, scale=2), nullable=True),
        sa.Column("cenario_dique", cenario_dique, nullable=True),
        sa.Column("justificativa", sa.Text(), nullable=False),
        sa.Column("revisor_nome", sa.String(length=120), nullable=False),
        sa.Column(
            "revisada_em", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["previsao_id"], ["previsoes.id"], name="fk_revisoes_previsao_id_previsoes"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("previsao_id"),
    )

    op.add_column("leituras_nivel", sa.Column("observacao", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("leituras_nivel", "observacao")
    op.drop_table("revisoes")
    decisao_revisao.drop(op.get_bind(), checkfirst=False)
    # cenario_dique NÃO é removido: pertence à revisão dbeb7fdafa19.
