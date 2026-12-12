import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum, Index, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, deferred, mapped_column

from app.config.database import Base


class StatusExecucao(str, enum.Enum):
    sucesso = "sucesso"
    erro = "erro"


class ExecucaoModelo(Base):
    """Cada execução do modelo MARÉ (scripts/rodar_mare.py), com o painel.json inteiro."""

    __tablename__ = "execucoes_modelo"
    __table_args__ = (Index("ix_execucoes_modelo_iniciada_em", "iniciada_em"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    iniciada_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finalizada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    versao_modelo: Mapped[str | None] = mapped_column(String(60))
    regua_m: Mapped[Decimal] = mapped_column(Numeric(4, 2))
    fonte_regua: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[StatusExecucao] = mapped_column(Enum(StatusExecucao, name="status_execucao"))
    mensagem: Mapped[str | None] = mapped_column(Text)
    previsao_tempo_baixada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # ~30 KB: só é carregado quando pedido (GET /execucoes/{id}/painel). Nulo depois da limpeza.
    painel: Mapped[dict | None] = deferred(mapped_column(JSONB))
    # Números principais, guardados pelo limpar_banco.py antes de apagar as previsões antigas.
    resumo: Mapped[dict | None] = mapped_column(JSONB)
    limpa_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
