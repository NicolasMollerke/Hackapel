from datetime import datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Index, Numeric, String, Text, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.config.database import Base
from app.config.tipos import DataHora


class EstadoProtecao(Base):
    """O que alguém informou sobre diques e bombas. Só se acrescenta: corrigir é registrar de novo.

    A validade é conferida na leitura por ML/v2/src/estado.py; vencido ou sem fonte volta a desconhecido.
    """

    __tablename__ = "estados_protecao"
    __table_args__ = (Index("ix_estados_protecao_registrado_em", "registrado_em"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    diques: Mapped[str] = mapped_column(String(20))
    bombas_fracao: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))
    fonte: Mapped[str] = mapped_column(String(200))
    registrado_em: Mapped[datetime] = mapped_column(DataHora)  # quando foi observado em campo
    validade_h: Mapped[int]
    observacoes: Mapped[str | None] = mapped_column(Text)
    # Exercício ou simulação: fica no histórico, nunca vira o estado vigente nem vai para o modelo.
    simulado: Mapped[bool] = mapped_column(default=False, server_default=false())
    agente_id: Mapped[int | None] = mapped_column(
        ForeignKey("agentes.id", name="fk_estados_protecao_agente_id_agentes"))
    agente_nome: Mapped[str] = mapped_column(String(120))
    criado_em: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())
