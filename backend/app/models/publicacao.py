from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config.database import Base
from app.config.tipos import DataHora, Json
from app.models.previsao import Previsao


class Publicacao(Base):
    """Previsão aprovada que a Defesa Civil liberou para o mapa da população.

    Só uma fica com estado "publicada" por vez (índice único): publicar outra marca a anterior
    como "substituida"; "retirada" é a decisão de tirar do ar antes do fim da validade.
    """

    __tablename__ = "publicacoes"
    __table_args__ = (
        Index("uq_publicacoes_vigente", "estado", unique=True,
              postgresql_where=text("estado = 'publicada'"), sqlite_where=text("estado = 'publicada'")),
        Index("ix_publicacoes_previsao_id", "previsao_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    previsao_id: Mapped[int] = mapped_column(
        ForeignKey("previsoes.id", name="fk_publicacoes_previsao_id_previsoes")
    )
    estado: Mapped[str] = mapped_column(String(20))  # publicada, substituida ou retirada
    justificativa: Mapped[str] = mapped_column(Text)
    agente_id: Mapped[int | None] = mapped_column(ForeignKey("agentes.id", name="fk_publicacoes_agente_id_agentes"))
    agente_nome: Mapped[str] = mapped_column(String(120))
    publicada_em: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())
    valida_ate: Mapped[datetime] = mapped_column(DataHora)
    encerrada_em: Mapped[datetime | None] = mapped_column(DataHora)
    encerrada_por: Mapped[str | None] = mapped_column(String(120))
    motivo_encerramento: Mapped[str | None] = mapped_column(Text)

    previsao: Mapped[Previsao] = relationship()


class CalculoMotor(Base):
    """Cache dos impactos condicionais calculados pelo MARÉ v2 (simulações e ajustes)."""

    __tablename__ = "calculos_motor"

    chave: Mapped[str] = mapped_column(String(64), primary_key=True)
    parametros: Mapped[dict] = mapped_column(Json)
    resultado: Mapped[dict] = mapped_column(Json)
    criado_em: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())
