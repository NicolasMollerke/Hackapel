"""cria microrregioes, leituras_nivel, alertas e alertas_microrregioes

Revision ID: dd17fa4ce19b
Revises: dbeb7fdafa19
Create Date: 2026-12-12 15:00:00.000000

Escrita à mão. Só cria objetos novos: o downgrade remove apenas o que esta
revisão cria. O tipo acao_alerta já existe (criado em dbeb7fdafa19 junto com
previsoes_areas) e é só reutilizado aqui: nunca é criado nem removido.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from geoalchemy2 import Geometry
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "dd17fa4ce19b"
down_revision: Union[str, Sequence[str], None] = "dbeb7fdafa19"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Tipos novos desta revisão (create_type=False: criados e removidos explicitamente abaixo).
estacao_nivel = postgresql.ENUM(
    "canal_sao_goncalo", "lagoa_dos_patos", "arroio_pelotas",
    name="estacao_nivel", create_type=False,
)
tipo_alerta = postgresql.ENUM(
    "evacuacao", "alerta_cheia", "interdicao_via", "abrigo_aberto", "informativo",
    name="tipo_alerta", create_type=False,
)
origem_alerta = postgresql.ENUM(
    "defesa_civil", "previsao_aprovada", "demonstracao",
    name="origem_alerta", create_type=False,
)
TIPOS_NOVOS = (estacao_nivel, tipo_alerta, origem_alerta)

# Tipo que JÁ EXISTE no banco: só referenciado.
acao_alerta = postgresql.ENUM(name="acao_alerta", create_type=False)


def upgrade() -> None:
    bind = op.get_bind()
    for tipo in TIPOS_NOVOS:
        tipo.create(bind, checkfirst=False)

    op.create_table(
        "microrregioes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("codigo", sa.String(length=20), nullable=False),
        sa.Column("nome", sa.String(length=120), nullable=False),
        sa.Column("codigo_macro", sa.String(length=10), nullable=False),
        sa.Column("macrorregiao", sa.String(length=80), nullable=False),
        sa.Column(
            "geom",
            Geometry(geometry_type="MULTIPOLYGON", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("codigo", name="uq_microrregioes_codigo"),
    )
    op.create_index(
        "idx_microrregioes_geom", "microrregioes", ["geom"], postgresql_using="gist"
    )

    op.create_table(
        "leituras_nivel",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("estacao", estacao_nivel, nullable=False),
        sa.Column("nivel_m", sa.Numeric(precision=4, scale=2), nullable=False),
        sa.Column("medido_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fonte", sa.String(length=120), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_leituras_nivel_estacao_medido_em", "leituras_nivel", ["estacao", "medido_em"]
    )

    op.create_table(
        "alertas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("previsao_id", sa.Integer(), nullable=True),
        sa.Column("tipo", tipo_alerta, nullable=False),
        sa.Column("titulo", sa.String(length=200), nullable=False),
        sa.Column("mensagem", sa.Text(), nullable=False),
        sa.Column(
            "orientacoes",
            postgresql.ARRAY(sa.Text()),
            server_default=sa.text("'{}'::text[]"),
            nullable=False,
        ),
        sa.Column("abrigo_indicado", sa.String(length=200), nullable=True),
        sa.Column("origem", origem_alerta, nullable=False),
        sa.Column(
            "publicado_em",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expira_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("encerrado", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.ForeignKeyConstraint(
            ["previsao_id"], ["previsoes.id"], name="fk_alertas_previsao_id_previsoes"
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "alertas_microrregioes",
        sa.Column("alerta_id", sa.Integer(), nullable=False),
        sa.Column("microrregiao_id", sa.Integer(), nullable=False),
        sa.Column("acao", acao_alerta, nullable=False),
        sa.ForeignKeyConstraint(
            ["alerta_id"],
            ["alertas.id"],
            name="fk_alertas_microrregioes_alerta_id_alertas",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["microrregiao_id"],
            ["microrregioes.id"],
            name="fk_alertas_microrregioes_microrregiao_id_microrregioes",
        ),
        sa.PrimaryKeyConstraint("alerta_id", "microrregiao_id"),
    )
    # A PK começa por alerta_id; este índice atende a busca por microrregião.
    op.create_index(
        "ix_alertas_microrregioes_microrregiao_id",
        "alertas_microrregioes",
        ["microrregiao_id"],
    )


def downgrade() -> None:
    # Ordem inversa do upgrade; tabelas antes dos tipos que elas usam.
    op.drop_index("ix_alertas_microrregioes_microrregiao_id", table_name="alertas_microrregioes")
    op.drop_table("alertas_microrregioes")
    op.drop_table("alertas")
    op.drop_index("ix_leituras_nivel_estacao_medido_em", table_name="leituras_nivel")
    op.drop_table("leituras_nivel")
    op.drop_index("idx_microrregioes_geom", table_name="microrregioes")
    op.drop_table("microrregioes")

    bind = op.get_bind()
    for tipo in reversed(TIPOS_NOVOS):
        tipo.drop(bind, checkfirst=False)
    # acao_alerta NÃO é removido: pertence à revisão dbeb7fdafa19.
