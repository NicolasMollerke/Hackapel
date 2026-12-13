"""Operações (P2): ocorrências, abrigos, estoque, voluntários, transportes e configurações.

Revision ID: e7b4d1a6c582
Revises: d5a2c7e91b34
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e7b4d1a6c582"
down_revision: Union[str, Sequence[str], None] = "d5a2c7e91b34"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DATA = sa.DateTime(timezone=True)
LISTA = sa.ARRAY(sa.Text())
AGORA = sa.text("now()")
ATIVO = sa.text("situacao IN ('designado', 'em_rota')")


def _id():
    return sa.Column("id", sa.Integer(), primary_key=True)


def _fk(de: str, coluna: str, tabela: str, nula: bool = True):
    return sa.Column(coluna, sa.Integer(), sa.ForeignKey(f"{tabela}.id", name=f"fk_{de}_{coluna}_{tabela}"), nullable=nula)


def _sim_nao(nome: str, padrao=False):
    return sa.Column(nome, sa.Boolean(), server_default=sa.true() if padrao else sa.false(), nullable=False)


def upgrade() -> None:
    op.create_table(
        "ocorrencias",
        _id(),
        sa.Column("chave_cliente", sa.String(64), nullable=False),
        sa.Column("origem", sa.String(20), nullable=False),
        sa.Column("tipo_original", sa.String(20), nullable=False),
        sa.Column("descricao", sa.Text()),
        sa.Column("pessoas", sa.Integer()),
        sa.Column("contato", sa.String(120)),
        sa.Column("endereco", sa.String(300)),
        sa.Column("lat", sa.Float()),
        sa.Column("lon", sa.Float()),
        sa.Column("precisao_m", sa.Float()),
        _fk("ocorrencias", "microrregiao_id", "microrregioes"),
        sa.Column("criada_em", DATA, nullable=False),
        sa.Column("recebida_em", DATA, server_default=AGORA, nullable=False),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("prioridade", sa.String(10), nullable=False),
        sa.Column("triagem", postgresql.JSONB(), nullable=False),
        _sim_nao("triagem_revisada"),
        sa.Column("situacao", sa.String(20), nullable=False),
        _fk("ocorrencias", "responsavel_id", "agentes"),
        sa.Column("responsavel_nome", sa.String(120)),
        _fk("ocorrencias", "duplicada_de_id", "ocorrencias"),
        sa.Column("desfecho", sa.Text()),
        sa.Column("encerrada_em", DATA),
        sa.Column("versao", sa.Integer(), server_default="1", nullable=False),
        _sim_nao("ficticia"),
        sa.UniqueConstraint("chave_cliente", name="uq_ocorrencias_chave_cliente"),
    )
    op.create_index("ix_ocorrencias_situacao", "ocorrencias", ["situacao"])
    op.create_table(
        "abrigos",
        _id(),
        sa.Column("nome", sa.String(160), nullable=False),
        sa.Column("endereco", sa.String(300), nullable=False),
        sa.Column("lat", sa.Float()),
        sa.Column("lon", sa.Float()),
        sa.Column("situacao", sa.String(20), nullable=False),
        sa.Column("capacidade", sa.Integer(), nullable=False),
        sa.Column("ocupacao", sa.Integer(), server_default="0", nullable=False),
        _sim_nao("acessivel"),
        _sim_nao("aceita_animais"),
        sa.Column("recursos", LISTA, nullable=False),
        sa.Column("necessidades", LISTA, nullable=False),
        sa.Column("contato", sa.String(120)),
        sa.Column("observacoes", sa.Text()),
        _sim_nao("ficticio"),
        sa.Column("atualizado_em", DATA, server_default=AGORA, nullable=False),
        sa.UniqueConstraint("nome", name="uq_abrigos_nome"),
        sa.CheckConstraint("ocupacao >= 0 AND ocupacao <= capacidade", name="ck_abrigos_ocupacao"),
    )
    op.create_table(
        "itens_estoque",
        _id(),
        _fk("itens_estoque", "abrigo_id", "abrigos", nula=False),
        sa.Column("nome", sa.String(120), nullable=False),
        sa.Column("unidade", sa.String(20), nullable=False),
        sa.Column("quantidade", sa.Numeric(12, 2), server_default="0", nullable=False),
        sa.Column("minimo", sa.Numeric(12, 2), server_default="0", nullable=False),
        sa.UniqueConstraint("abrigo_id", "nome", name="uq_itens_estoque_abrigo_nome"),
        sa.CheckConstraint("quantidade >= 0", name="ck_itens_estoque_quantidade"),
    )
    op.create_table(
        "movimentos_estoque",
        _id(),
        _fk("movimentos_estoque", "item_id", "itens_estoque", nula=False),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("quantidade", sa.Numeric(12, 2), nullable=False),
        sa.Column("saldo", sa.Numeric(12, 2), nullable=False),
        sa.Column("origem_destino", sa.String(200)),
        _fk("movimentos_estoque", "agente_id", "agentes"),
        sa.Column("agente_nome", sa.String(120), nullable=False),
        sa.Column("quando", DATA, server_default=AGORA, nullable=False),
    )
    op.create_index("ix_movimentos_estoque_item_id", "movimentos_estoque", ["item_id"])
    op.create_table(
        "voluntarios",
        _id(),
        sa.Column("nome", sa.String(120), nullable=False),
        sa.Column("contato", sa.String(120)),
        sa.Column("habilidades", LISTA, nullable=False),
        _sim_nao("dirige"),
        _sim_nao("disponivel", True),
        _fk("voluntarios", "abrigo_id", "abrigos"),
        _sim_nao("ficticio"),
    )
    op.create_table(
        "transportes",
        _id(),
        sa.Column("origem", sa.String(300), nullable=False),
        _fk("transportes", "abrigo_id", "abrigos", nula=False),
        _fk("transportes", "ocorrencia_id", "ocorrencias"),
        sa.Column("pessoas", sa.Integer(), nullable=False),
        _sim_nao("precisa_acessivel"),
        _sim_nao("com_animais"),
        sa.Column("situacao", sa.String(20), nullable=False),
        _fk("transportes", "voluntario_id", "voluntarios"),
        _sim_nao("ficticio"),
        sa.Column("criado_em", DATA, server_default=AGORA, nullable=False),
        sa.Column("atualizado_em", DATA, server_default=AGORA, nullable=False),
        sa.CheckConstraint("pessoas > 0", name="ck_transportes_pessoas"),
    )
    op.create_index("uq_transportes_voluntario_ativo", "transportes", ["voluntario_id"], unique=True, postgresql_where=ATIVO)
    op.create_table(
        "configuracoes",
        sa.Column("chave", sa.String(60), primary_key=True),
        sa.Column("valor", sa.Integer(), nullable=False),
        sa.Column("alterada_por", sa.String(120), nullable=False),
        sa.Column("alterada_em", DATA, server_default=AGORA, nullable=False),
    )


def downgrade() -> None:
    for tabela in ("configuracoes", "transportes", "voluntarios", "movimentos_estoque", "itens_estoque", "abrigos",
                   "ocorrencias"):
        op.drop_table(tabela)
