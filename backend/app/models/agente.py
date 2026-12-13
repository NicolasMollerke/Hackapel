import enum
from datetime import datetime

from sqlalchemy import Enum, ForeignKey, Index, String, func, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config.database import Base
from app.config.tipos import DataHora, Json


class Perfil(str, enum.Enum):
    """Do menor para o maior: cada perfil faz o que os anteriores fazem."""

    consulta = "consulta"
    revisao = "revisao"
    publicacao = "publicacao"
    administracao = "administracao"


class Agente(Base):
    """Quem usa a central da Defesa Civil."""

    __tablename__ = "agentes"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario: Mapped[str] = mapped_column(String(60), unique=True)
    nome: Mapped[str] = mapped_column(String(120))
    perfil: Mapped[Perfil] = mapped_column(Enum(Perfil, name="perfil_agente"))
    senha_hash: Mapped[str] = mapped_column(String(200))
    ativo: Mapped[bool] = mapped_column(default=True, server_default=true())
    criado_em: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())


class SessaoAgente(Base):
    """Sessão aberta no painel. Guarda só o resumo (sha256) do token."""

    __tablename__ = "sessoes_agente"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    agente_id: Mapped[int] = mapped_column(
        ForeignKey("agentes.id", name="fk_sessoes_agente_agente_id_agentes", ondelete="CASCADE")
    )
    expira_em: Mapped[datetime] = mapped_column(DataHora)
    agente: Mapped[Agente] = relationship(lazy="joined")


class EventoAuditoria(Base):
    """Registro de decisões, falhas e mudanças. Só recebe linhas novas; a limpeza do banco não o toca."""

    __tablename__ = "eventos_auditoria"
    __table_args__ = (
        Index("ix_eventos_auditoria_quando", "quando"),
        Index("ix_eventos_auditoria_entidade", "entidade", "entidade_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    quando: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())
    agente_id: Mapped[int | None] = mapped_column(
        ForeignKey("agentes.id", name="fk_eventos_auditoria_agente_id_agentes")
    )
    agente_nome: Mapped[str] = mapped_column(String(120))  # "sistema" quando não foi uma pessoa
    acao: Mapped[str] = mapped_column(String(60))
    entidade: Mapped[str] = mapped_column(String(40))
    entidade_id: Mapped[str | None] = mapped_column(String(40))
    detalhes: Mapped[dict | None] = mapped_column(Json)
