"""Central da Defesa Civil (P0): agentes, auditoria, publicações e previsões do v2 por inteiro.

- agentes, sessoes_agente e eventos_auditoria: quem fez o quê, com autorização na API;
- publicacoes: o que a população vê passa a ser uma decisão própria, separada da revisão;
- previsoes: cenário A a G, horizonte em horas, P05/P50/P95, valor esperado e detalhes;
- manchas: chave com todos os parâmetros da geometria (a grade de 2,5 cm fica só para o v1);
- leituras e execuções: régua, horário da medição, qualidade e etapa do erro;
- níveis com 3 casas (milímetros): com 2, níveis diferentes viravam o mesmo número.

Revision ID: c3e8a1f0b2d4
Revises: b7d41c2e9a03
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c3e8a1f0b2d4"
down_revision: Union[str, Sequence[str], None] = "b7d41c2e9a03"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

perfil = postgresql.ENUM(
    "consulta", "revisao", "publicacao", "administracao", name="perfil_agente", create_type=False
)
cenario_dique = postgresql.ENUM(name="cenario_dique", create_type=False)  # já existe
JSONB = postgresql.JSONB(astext_type=sa.Text())
DATA = sa.DateTime(timezone=True)
AGORA = sa.text("now()")

# (tabela, coluna): de Numeric(4,2) ou (4,3) para Numeric(6,3)
NIVEIS = [
    ("leituras_nivel", "nivel_m", 2, False),
    ("execucoes_modelo", "regua_m", 2, True),  # passa a aceitar nulo: falha antes de saber o nível
    ("previsoes", "nivel_canal_m", 2, True),
    ("previsoes", "nivel_min_m", 2, True),
    ("previsoes", "nivel_max_m", 2, True),
    ("revisoes", "nivel_ajustado_m", 2, True),
    ("manchas", "nivel_regua_m", 3, False),
]


def _agente(tabela: str) -> sa.Column:
    return sa.Column("agente_id", sa.Integer(), sa.ForeignKey("agentes.id", name=f"fk_{tabela}_agente_id_agentes"))


def upgrade() -> None:
    perfil.create(op.get_bind(), checkfirst=False)
    op.create_table(
        "agentes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario", sa.String(60), nullable=False, unique=True),
        sa.Column("nome", sa.String(120), nullable=False),
        sa.Column("perfil", perfil, nullable=False),
        sa.Column("senha_hash", sa.String(200), nullable=False),
        sa.Column("ativo", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("criado_em", DATA, server_default=AGORA, nullable=False),
    )
    op.create_table(
        "sessoes_agente",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column(
            "agente_id", sa.Integer(),
            sa.ForeignKey("agentes.id", name="fk_sessoes_agente_agente_id_agentes", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("expira_em", DATA, nullable=False),
    )
    op.create_table(
        "eventos_auditoria",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("quando", DATA, server_default=AGORA, nullable=False),
        _agente("eventos_auditoria"),
        sa.Column("agente_nome", sa.String(120), nullable=False),
        sa.Column("acao", sa.String(60), nullable=False),
        sa.Column("entidade", sa.String(40), nullable=False),
        sa.Column("entidade_id", sa.String(40)),
        sa.Column("detalhes", JSONB),
    )
    op.create_index("ix_eventos_auditoria_quando", "eventos_auditoria", ["quando"])
    op.create_index("ix_eventos_auditoria_entidade", "eventos_auditoria", ["entidade", "entidade_id"])

    op.create_table(
        "calculos_motor",
        sa.Column("chave", sa.String(64), primary_key=True),
        sa.Column("parametros", JSONB, nullable=False),
        sa.Column("resultado", JSONB, nullable=False),
        sa.Column("criado_em", DATA, server_default=AGORA, nullable=False),
    )

    for tabela, coluna, casas, nulo in NIVEIS:
        op.alter_column(
            tabela, coluna, existing_type=sa.Numeric(4, casas), type_=sa.Numeric(6, 3), nullable=nulo
        )

    op.add_column("leituras_nivel", sa.Column("referencia", sa.String(20)))
    # Nas leituras antigas recebida_em fica nula: não se sabe quando chegaram.
    op.add_column("leituras_nivel", sa.Column("recebida_em", DATA))
    op.alter_column("leituras_nivel", "recebida_em", existing_type=DATA, server_default=AGORA)
    op.add_column("leituras_nivel", sa.Column("qualidade", sa.String(20)))
    op.add_column("leituras_nivel", sa.Column("chave_origem", sa.String(120)))
    op.create_unique_constraint("uq_leituras_nivel_chave_origem", "leituras_nivel", ["chave_origem"])
    op.add_column("leituras_nivel", _agente("leituras_nivel"))

    op.add_column("execucoes_modelo", sa.Column("referencia", sa.String(20)))
    op.add_column("execucoes_modelo", sa.Column("regua_medida_em", DATA))
    op.add_column("execucoes_modelo", sa.Column("qualidade_regua", sa.String(20)))
    op.add_column("execucoes_modelo", sa.Column("etapa_erro", sa.String(20)))

    op.alter_column("previsoes", "cenario_dique", existing_type=cenario_dique, nullable=True)
    for coluna in (
        sa.Column("cenario", sa.String(1)),
        sa.Column("referencia", sa.String(20)),
        sa.Column("emitida_em", DATA),
        sa.Column("alvo_em", DATA),
        sa.Column("tipo_impacto", sa.String(15), server_default="distribuicao", nullable=False),
        sa.Column("domicilios_p05", sa.Integer()),
        sa.Column("domicilios_p95", sa.Integer()),
        sa.Column("domicilios_esperado", sa.Numeric(10, 1)),
        sa.Column("prob_atencao", sa.Numeric(5, 4)),
        sa.Column("chuva_24h_mm", sa.Numeric(6, 1)),
        sa.Column("confiabilidade", sa.Text()),
        sa.Column("detalhes", JSONB),
    ):
        op.add_column("previsoes", coluna)
    # Os nomes antigos são apelidos de A e D. O resto do histórico não é preenchido.
    op.execute("UPDATE previsoes SET cenario = CASE cenario_dique WHEN 'resiste' THEN 'A' ELSE 'D' END "
               "WHERE origem = 'modelo_mare'")

    op.alter_column("manchas", "cenario_dique", existing_type=cenario_dique, nullable=True)
    op.add_column("manchas", sa.Column("cenario", sa.String(1)))
    op.add_column("manchas", sa.Column("chave", sa.String(64)))
    op.add_column("manchas", sa.Column("parametros", JSONB))
    op.drop_constraint("uq_manchas_versao_cenario_nivel_acao", "manchas", type_="unique")
    op.create_index(
        "uq_manchas_versao_cenario_nivel_acao", "manchas",
        ["versao_modelo", "cenario_dique", "nivel_regua_m", "acao"],
        unique=True, postgresql_where=sa.text("chave IS NULL"),
    )
    op.create_index(
        "uq_manchas_chave_acao", "manchas", ["chave", "acao"],
        unique=True, postgresql_where=sa.text("chave IS NOT NULL"),
    )

    op.add_column("revisoes", sa.Column("cenario", sa.String(1)))
    op.add_column("revisoes", sa.Column(
        "previsao_derivada_id", sa.Integer(),
        sa.ForeignKey("previsoes.id", name="fk_revisoes_previsao_derivada_id_previsoes"),
    ))
    op.add_column("revisoes", sa.Column("diferencas", JSONB))
    op.add_column("revisoes", _agente("revisoes"))

    op.add_column("alertas", sa.Column("encerrado_em", DATA))
    op.add_column("alertas", sa.Column("encerrado_por", sa.String(120)))
    op.add_column("alertas", sa.Column("rascunho", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("alertas", _agente("alertas"))
    op.add_column("alertas", sa.Column("autor_nome", sa.String(120)))
    op.add_column("alertas", sa.Column("justificativa", sa.Text()))
    op.add_column("alertas", sa.Column("envio", JSONB))

    op.create_table(
        "publicacoes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "previsao_id", sa.Integer(),
            sa.ForeignKey("previsoes.id", name="fk_publicacoes_previsao_id_previsoes"), nullable=False,
        ),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("justificativa", sa.Text(), nullable=False),
        _agente("publicacoes"),
        sa.Column("agente_nome", sa.String(120), nullable=False),
        sa.Column("publicada_em", DATA, server_default=AGORA, nullable=False),
        sa.Column("valida_ate", DATA, nullable=False),
        sa.Column("encerrada_em", DATA),
        sa.Column("encerrada_por", sa.String(120)),
        sa.Column("motivo_encerramento", sa.Text()),
    )
    op.create_index("ix_publicacoes_previsao_id", "publicacoes", ["previsao_id"])
    op.create_index(
        "uq_publicacoes_vigente", "publicacoes", ["estado"],
        unique=True, postgresql_where=sa.text("estado = 'publicada'"),
    )


def downgrade() -> None:
    """Volta ao esquema anterior. Só sai o que ele não comporta: rascunhos, tentativas sem nível,
    manchas e previsões do v2 fora de A e D e as versões derivadas de ajustes."""
    op.drop_table("publicacoes")

    # Um rascunho viraria aviso publicado no esquema antigo.
    op.execute("DELETE FROM alertas WHERE rascunho")
    for coluna in ("envio", "justificativa", "autor_nome", "agente_id", "rascunho", "encerrado_por", "encerrado_em"):
        op.drop_column("alertas", coluna)

    for coluna in ("agente_id", "diferencas", "previsao_derivada_id", "cenario"):
        op.drop_column("revisoes", coluna)

    fora = "SELECT id FROM previsoes WHERE cenario_dique IS NULL OR tipo_impacto = 'condicional'"
    op.execute(f"DELETE FROM revisoes WHERE previsao_id IN ({fora})")
    op.execute(f"UPDATE alertas SET previsao_id = NULL WHERE previsao_id IN ({fora})")
    op.execute(f"UPDATE previsoes SET previsao_origem_id = NULL WHERE previsao_origem_id IN ({fora})")
    op.execute("DELETE FROM previsoes WHERE cenario_dique IS NULL OR tipo_impacto = 'condicional'")
    op.execute("DELETE FROM previsoes_manchas WHERE mancha_id IN (SELECT id FROM manchas WHERE chave IS NOT NULL)")
    op.execute("DELETE FROM manchas WHERE chave IS NOT NULL")

    op.drop_index("uq_manchas_chave_acao", table_name="manchas")
    op.drop_index("uq_manchas_versao_cenario_nivel_acao", table_name="manchas")
    op.create_unique_constraint(
        "uq_manchas_versao_cenario_nivel_acao", "manchas",
        ["versao_modelo", "cenario_dique", "nivel_regua_m", "acao"],
    )
    for coluna in ("parametros", "chave", "cenario"):
        op.drop_column("manchas", coluna)
    op.alter_column("manchas", "cenario_dique", existing_type=cenario_dique, nullable=False)

    for coluna in ("detalhes", "confiabilidade", "chuva_24h_mm", "prob_atencao", "domicilios_esperado",
                   "domicilios_p95", "domicilios_p05", "tipo_impacto", "alvo_em", "emitida_em", "referencia",
                   "cenario"):
        op.drop_column("previsoes", coluna)
    op.alter_column("previsoes", "cenario_dique", existing_type=cenario_dique, nullable=False)

    op.execute("DELETE FROM execucoes_modelo WHERE regua_m IS NULL")
    for coluna in ("etapa_erro", "qualidade_regua", "regua_medida_em", "referencia"):
        op.drop_column("execucoes_modelo", coluna)

    op.drop_constraint("uq_leituras_nivel_chave_origem", "leituras_nivel", type_="unique")
    for coluna in ("agente_id", "chave_origem", "qualidade", "recebida_em", "referencia"):
        op.drop_column("leituras_nivel", coluna)

    for tabela, coluna, casas, nulo in NIVEIS:
        op.alter_column(
            tabela, coluna, existing_type=sa.Numeric(6, 3), type_=sa.Numeric(4, casas),
            nullable=False if coluna == "regua_m" else nulo,
        )

    op.drop_table("calculos_motor")
    op.drop_table("eventos_auditoria")
    op.drop_table("sessoes_agente")
    op.drop_table("agentes")
    perfil.drop(op.get_bind(), checkfirst=False)
