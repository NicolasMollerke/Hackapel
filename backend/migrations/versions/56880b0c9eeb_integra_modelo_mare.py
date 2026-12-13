"""integra o modelo MARÉ: execuções, manchas reaproveitáveis, impactos, alertas de tempo e suscetibilidade

Revision ID: 56880b0c9eeb
Revises: dd17fa4ce19b
Create Date: 2026-12-12 19:00:00.000000

Escrita à mão. O upgrade só cria objetos novos e acrescenta colunas a previsoes
(nada é apagado; as previsões existentes ficam com origem = cenario_cotas).
Os tipos acao_alerta e cenario_dique já existem (dbeb7fdafa19) e são só reutilizados.

Desenho para economizar espaço:
- manchas: a mancha só depende da versão do modelo, do cenário do dique e do nível da
  régua (no passo de 2,5 cm do modelo); é gravada uma vez e reaproveitada por todas as
  previsões, de todos os horizontes e dias, com o mesmo nível central;
- previsoes_manchas: liga cada previsão do MARÉ às suas manchas (uma por ação). Com chave
  estrangeira dos dois lados: o banco garante que uma mancha em uso não é apagada;
- blocos_suscetibilidade: uma vez por versão do modelo (não depende de chuva nem régua);
- execucoes_modelo.resumo / limpa_em: o limpar_banco.py guarda os números antes de apagar
  as previsões antigas.

Downgrade: remove só o que esta revisão cria. nivel_canal_m volta a ser NOT NULL; previsões
com nivel_canal_m nulo (só possíveis depois desta revisão) são apagadas antes, e os alertas
que apontavam para elas ficam com previsao_id nulo.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from geoalchemy2 import Geometry
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "56880b0c9eeb"
down_revision: Union[str, Sequence[str], None] = "dd17fa4ce19b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Tipos novos desta revisão (create_type=False: criados e removidos explicitamente abaixo).
status_execucao = postgresql.ENUM("sucesso", "erro", name="status_execucao", create_type=False)
origem_previsao = postgresql.ENUM(
    "cenario_cotas", "modelo_mare", name="origem_previsao", create_type=False
)
nivel_alerta_tempo = postgresql.ENUM(
    "verde", "amarelo", "laranja", "vermelho", name="nivel_alerta_tempo", create_type=False
)
TIPOS_NOVOS = (status_execucao, origem_previsao, nivel_alerta_tempo)

# Tipos que JÁ EXISTEM no banco (dbeb7fdafa19): só referenciados.
acao_alerta = postgresql.ENUM(name="acao_alerta", create_type=False)
cenario_dique = postgresql.ENUM(name="cenario_dique", create_type=False)


def upgrade() -> None:
    bind = op.get_bind()
    for tipo in TIPOS_NOVOS:
        tipo.create(bind, checkfirst=False)

    op.create_table(
        "execucoes_modelo",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column(
            "iniciada_em", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("finalizada_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("versao_modelo", sa.String(length=60), nullable=True),
        sa.Column("regua_m", sa.Numeric(precision=4, scale=2), nullable=False),
        sa.Column("fonte_regua", sa.String(length=200), nullable=True),
        sa.Column("status", status_execucao, nullable=False),
        sa.Column("mensagem", sa.Text(), nullable=True),
        sa.Column("previsao_tempo_baixada_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("painel", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("resumo", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("limpa_em", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_execucoes_modelo_iniciada_em", "execucoes_modelo", ["iniciada_em"])

    op.alter_column(
        "previsoes", "nivel_canal_m", existing_type=sa.Numeric(precision=4, scale=2), nullable=True
    )
    op.add_column(
        "previsoes",
        sa.Column(
            "origem",
            origem_previsao,
            server_default=sa.text("'cenario_cotas'::origem_previsao"),
            nullable=False,
        ),
    )
    op.add_column("previsoes", sa.Column("execucao_id", sa.Integer(), nullable=True))
    op.add_column("previsoes", sa.Column("horizonte_dias", sa.Integer(), nullable=True))
    op.add_column(
        "previsoes",
        sa.Column("simulacao", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_foreign_key(
        "fk_previsoes_execucao_id_execucoes_modelo",
        "previsoes",
        "execucoes_modelo",
        ["execucao_id"],
        ["id"],
    )
    op.create_index("ix_previsoes_execucao_id", "previsoes", ["execucao_id"])

    op.create_table(
        "manchas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("versao_modelo", sa.String(length=60), nullable=False),
        sa.Column("cenario_dique", cenario_dique, nullable=False),
        sa.Column("nivel_regua_m", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("acao", acao_alerta, nullable=False),
        sa.Column(
            "geom",
            Geometry(geometry_type="MULTIPOLYGON", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.Column(
            "criada_em", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "versao_modelo",
            "cenario_dique",
            "nivel_regua_m",
            "acao",
            name="uq_manchas_versao_cenario_nivel_acao",
        ),
    )
    op.create_index("idx_manchas_geom", "manchas", ["geom"], postgresql_using="gist")

    op.create_table(
        "previsoes_manchas",
        sa.Column("previsao_id", sa.Integer(), nullable=False),
        sa.Column("mancha_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["previsao_id"],
            ["previsoes.id"],
            name="fk_previsoes_manchas_previsao_id_previsoes",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["mancha_id"], ["manchas.id"], name="fk_previsoes_manchas_mancha_id_manchas"
        ),
        sa.PrimaryKeyConstraint("previsao_id", "mancha_id"),
    )
    # A PK começa por previsao_id; este índice atende "quais previsões usam esta mancha".
    op.create_index("ix_previsoes_manchas_mancha_id", "previsoes_manchas", ["mancha_id"])

    op.create_table(
        "impactos_bairro",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("previsao_id", sa.Integer(), nullable=False),
        sa.Column("bairro", sa.String(length=120), nullable=False),
        sa.Column("domicilios", sa.Integer(), nullable=False),
        sa.Column("prof_media_m", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.ForeignKeyConstraint(
            ["previsao_id"],
            ["previsoes.id"],
            name="fk_impactos_bairro_previsao_id_previsoes",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_impactos_bairro_previsao_id", "impactos_bairro", ["previsao_id"])

    op.create_table(
        "alertas_tempo",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("execucao_id", sa.Integer(), nullable=False),
        sa.Column("dia", sa.Date(), nullable=False),
        sa.Column("ameaca", sa.String(length=60), nullable=False),
        sa.Column("nivel", nivel_alerta_tempo, nullable=False),
        sa.Column("valor", sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column("detalhe", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["execucao_id"],
            ["execucoes_modelo.id"],
            name="fk_alertas_tempo_execucao_id_execucoes_modelo",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_alertas_tempo_execucao_id_dia", "alertas_tempo", ["execucao_id", "dia"])

    op.create_table(
        "blocos_suscetibilidade",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("versao_modelo", sa.String(length=60), nullable=False),
        sa.Column("suscetibilidade", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("imoveis", sa.Integer(), nullable=False),
        sa.Column(
            "geom",
            Geometry(geometry_type="POLYGON", srid=4326, spatial_index=False),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_blocos_suscetibilidade_versao_modelo", "blocos_suscetibilidade", ["versao_modelo"]
    )
    op.create_index(
        "idx_blocos_suscetibilidade_geom",
        "blocos_suscetibilidade",
        ["geom"],
        postgresql_using="gist",
    )


def downgrade() -> None:
    # Ordem inversa do upgrade; tabelas antes dos tipos que elas usam.
    op.drop_index("idx_blocos_suscetibilidade_geom", table_name="blocos_suscetibilidade")
    op.drop_index("ix_blocos_suscetibilidade_versao_modelo", table_name="blocos_suscetibilidade")
    op.drop_table("blocos_suscetibilidade")
    op.drop_index("ix_alertas_tempo_execucao_id_dia", table_name="alertas_tempo")
    op.drop_table("alertas_tempo")
    op.drop_index("ix_impactos_bairro_previsao_id", table_name="impactos_bairro")
    op.drop_table("impactos_bairro")
    op.drop_index("ix_previsoes_manchas_mancha_id", table_name="previsoes_manchas")
    op.drop_table("previsoes_manchas")
    op.drop_index("idx_manchas_geom", table_name="manchas")
    op.drop_table("manchas")

    # Previsões sem nível do canal não cabem no esquema anterior (NOT NULL).
    op.execute(
        "UPDATE alertas SET previsao_id = NULL "
        "WHERE previsao_id IN (SELECT id FROM previsoes WHERE nivel_canal_m IS NULL)"
    )
    op.execute(
        "UPDATE previsoes SET previsao_origem_id = NULL "
        "WHERE previsao_origem_id IN (SELECT id FROM previsoes WHERE nivel_canal_m IS NULL)"
    )
    op.execute("DELETE FROM previsoes WHERE nivel_canal_m IS NULL")  # áreas saem por CASCADE

    op.drop_index("ix_previsoes_execucao_id", table_name="previsoes")
    op.drop_constraint("fk_previsoes_execucao_id_execucoes_modelo", "previsoes", type_="foreignkey")
    op.drop_column("previsoes", "simulacao")
    op.drop_column("previsoes", "horizonte_dias")
    op.drop_column("previsoes", "execucao_id")
    op.drop_column("previsoes", "origem")
    op.alter_column(
        "previsoes", "nivel_canal_m", existing_type=sa.Numeric(precision=4, scale=2), nullable=False
    )

    op.drop_index("ix_execucoes_modelo_iniciada_em", table_name="execucoes_modelo")
    op.drop_table("execucoes_modelo")

    bind = op.get_bind()
    for tipo in reversed(TIPOS_NOVOS):
        tipo.drop(bind, checkfirst=False)
    # acao_alerta e cenario_dique NÃO são removidos: pertencem à revisão dbeb7fdafa19.
