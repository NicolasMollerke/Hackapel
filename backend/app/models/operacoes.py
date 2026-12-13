"""Operações (P2): ocorrências vindas do app, abrigos, estoque, voluntários, transportes e configurações.

O histórico de cada item fica em eventos_auditoria (entidade + entidade_id), sem dados pessoais.
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String, Text, UniqueConstraint, false, func, text, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config.database import Base
from app.config.tipos import DataHora, Json, ListaTexto


def _fk(tabela: str, de: str, coluna: str, **extra) -> ForeignKey:
    return ForeignKey(f"{tabela}.id", name=f"fk_{de}_{coluna}_{tabela}", **extra)


class Ocorrencia(Base):
    """Pedido ou relato. `tipo_original` e `descricao` são o que a pessoa enviou e nunca mudam; a triagem
    muda só `tipo`, `prioridade`, `situacao` e `responsavel`."""

    __tablename__ = "ocorrencias"
    __table_args__ = (
        # Enviar de novo (fila offline, tempo esgotado) devolve o registro que já existe.
        UniqueConstraint("chave_cliente", name="uq_ocorrencias_chave_cliente"),
        Index("ix_ocorrencias_situacao", "situacao"),
        Index("ix_ocorrencias_aparelho", "aparelho"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    chave_cliente: Mapped[str] = mapped_column(String(64))
    origem: Mapped[str] = mapped_column(String(20))  # app ou central
    tipo_original: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str | None] = mapped_column(Text)
    pessoas: Mapped[int | None]
    contato: Mapped[str | None] = mapped_column(String(120))  # dado pessoal: só perfil de revisão em diante
    endereco: Mapped[str | None] = mapped_column(String(300))
    lat: Mapped[float | None]
    lon: Mapped[float | None]
    precisao_m: Mapped[float | None]
    microrregiao_id: Mapped[int | None] = mapped_column(_fk("microrregioes", "ocorrencias", "microrregiao_id"))
    criada_em: Mapped[datetime] = mapped_column(DataHora)  # relógio do aparelho
    recebida_em: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())

    tipo: Mapped[str] = mapped_column(String(20))
    prioridade: Mapped[str] = mapped_column(String(10))  # critica, alta, media, baixa
    triagem: Mapped[dict] = mapped_column(Json)  # sugestão das regras, com os motivos
    triagem_revisada: Mapped[bool] = mapped_column(default=False, server_default=false())
    situacao: Mapped[str] = mapped_column(String(20))  # recebida, em_atendimento, atendida, encerrada
    responsavel_id: Mapped[int | None] = mapped_column(_fk("agentes", "ocorrencias", "responsavel_id"))
    responsavel_nome: Mapped[str | None] = mapped_column(String(120))
    duplicada_de_id: Mapped[int | None] = mapped_column(_fk("ocorrencias", "ocorrencias", "duplicada_de_id"))
    desfecho: Mapped[str | None] = mapped_column(Text)
    encerrada_em: Mapped[datetime | None] = mapped_column(DataHora)
    versao: Mapped[int] = mapped_column(default=1, server_default=text("1"))
    ficticia: Mapped[bool] = mapped_column(default=False, server_default=false())
    # SOS repetido: o mesmo aparelho (identificador anônimo gerado no app) soma toques no mesmo registro.
    aparelho: Mapped[str | None] = mapped_column(String(64))  # nunca sai da API
    toques: Mapped[int | None] = mapped_column(default=1, server_default=text("1"))  # nulo nos registros antigos = 1
    ultima_em: Mapped[datetime | None] = mapped_column(DataHora)  # último toque recebido
    historico: Mapped[list | None] = mapped_column(Json)  # [{em, lat, lon, toques}], os 50 mais recentes
    marcas: Mapped[list | None] = mapped_column(Json)  # agrupado, acima_do_limite, fora_da_regiao, relogio_do_aparelho


class OcorrenciaChave(Base):
    """Cada chave que o app usou para um pedido. Reenviar a mesma chave nunca conta outro toque."""

    __tablename__ = "ocorrencias_chaves"
    __table_args__ = (Index("ix_ocorrencias_chaves_ocorrencia_id", "ocorrencia_id"),)

    chave: Mapped[str] = mapped_column(String(64), primary_key=True)
    ocorrencia_id: Mapped[int] = mapped_column(_fk("ocorrencias", "ocorrencias_chaves", "ocorrencia_id"))
    toques: Mapped[int] = mapped_column(default=1, server_default=text("1"))  # o maior que esta chave já mandou
    criada_em: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())


class Abrigo(Base):
    __tablename__ = "abrigos"
    __table_args__ = (
        UniqueConstraint("nome", name="uq_abrigos_nome"),
        CheckConstraint("ocupacao >= 0 AND ocupacao <= capacidade", name="ck_abrigos_ocupacao"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(160))
    endereco: Mapped[str] = mapped_column(String(300))
    lat: Mapped[float | None]
    lon: Mapped[float | None]
    situacao: Mapped[str] = mapped_column(String(20))  # aberto, preparando, fechado
    capacidade: Mapped[int]
    ocupacao: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    acessivel: Mapped[bool] = mapped_column(default=False, server_default=false())
    aceita_animais: Mapped[bool] = mapped_column(default=False, server_default=false())
    recursos: Mapped[list[str]] = mapped_column(ListaTexto, default=list)
    necessidades: Mapped[list[str]] = mapped_column(ListaTexto, default=list)
    contato: Mapped[str | None] = mapped_column(String(120))  # interno
    observacoes: Mapped[str | None] = mapped_column(Text)  # interno
    ficticio: Mapped[bool] = mapped_column(default=False, server_default=false())
    atualizado_em: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())


class ItemEstoque(Base):
    __tablename__ = "itens_estoque"
    __table_args__ = (
        UniqueConstraint("abrigo_id", "nome", name="uq_itens_estoque_abrigo_nome"),
        CheckConstraint("quantidade >= 0", name="ck_itens_estoque_quantidade"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    abrigo_id: Mapped[int] = mapped_column(_fk("abrigos", "itens_estoque", "abrigo_id"))
    nome: Mapped[str] = mapped_column(String(120))
    unidade: Mapped[str] = mapped_column(String(20))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, server_default=text("0"))
    minimo: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, server_default=text("0"))


class MovimentoEstoque(Base):
    """Só recebe linhas novas: a soma dos movimentos é a quantidade do item."""

    __tablename__ = "movimentos_estoque"
    __table_args__ = (Index("ix_movimentos_estoque_item_id", "item_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(_fk("itens_estoque", "movimentos_estoque", "item_id"))
    tipo: Mapped[str] = mapped_column(String(20))  # doacao, saida, transferencia
    quantidade: Mapped[Decimal] = mapped_column(Numeric(12, 2))  # negativa na saída
    saldo: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    origem_destino: Mapped[str | None] = mapped_column(String(200))
    agente_id: Mapped[int | None] = mapped_column(_fk("agentes", "movimentos_estoque", "agente_id"))
    agente_nome: Mapped[str] = mapped_column(String(120))
    quando: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())
    item: Mapped[ItemEstoque] = relationship()


class Voluntario(Base):
    __tablename__ = "voluntarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    contato: Mapped[str | None] = mapped_column(String(120))  # dado pessoal
    habilidades: Mapped[list[str]] = mapped_column(ListaTexto, default=list)
    dirige: Mapped[bool] = mapped_column(default=False, server_default=false())
    disponivel: Mapped[bool] = mapped_column(default=True, server_default=true())
    abrigo_id: Mapped[int | None] = mapped_column(_fk("abrigos", "voluntarios", "abrigo_id"))
    ficticio: Mapped[bool] = mapped_column(default=False, server_default=false())


_ATIVO = "situacao IN ('designado', 'em_rota')"


class Transporte(Base):
    __tablename__ = "transportes"
    __table_args__ = (
        # Uma pessoa voluntária só pode estar em um transporte ativo por vez.
        Index("uq_transportes_voluntario_ativo", "voluntario_id", unique=True,
              postgresql_where=text(_ATIVO), sqlite_where=text(_ATIVO)),
        CheckConstraint("pessoas > 0", name="ck_transportes_pessoas"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    origem: Mapped[str] = mapped_column(String(300))
    abrigo_id: Mapped[int] = mapped_column(_fk("abrigos", "transportes", "abrigo_id"))
    ocorrencia_id: Mapped[int | None] = mapped_column(_fk("ocorrencias", "transportes", "ocorrencia_id"))
    pessoas: Mapped[int]
    precisa_acessivel: Mapped[bool] = mapped_column(default=False, server_default=false())
    com_animais: Mapped[bool] = mapped_column(default=False, server_default=false())
    situacao: Mapped[str] = mapped_column(String(20))  # pedido, designado, em_rota, concluido, cancelado
    voluntario_id: Mapped[int | None] = mapped_column(_fk("voluntarios", "transportes", "voluntario_id"))
    ficticio: Mapped[bool] = mapped_column(default=False, server_default=false())
    criado_em: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())
    atualizado_em: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())


class Configuracao(Base):
    __tablename__ = "configuracoes"

    chave: Mapped[str] = mapped_column(String(60), primary_key=True)
    valor: Mapped[int]
    alterada_por: Mapped[str] = mapped_column(String(120))
    alterada_em: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())
