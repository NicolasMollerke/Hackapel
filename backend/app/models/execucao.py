import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Enum, Index, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, deferred, mapped_column

from app.config.database import Base
from app.config.tipos import DataHora, Json


class StatusExecucao(str, enum.Enum):
    sucesso = "sucesso"
    erro = "erro"


class ExecucaoModelo(Base):
    """Cada execução do modelo MARÉ (scripts/rodar_mare.py), com o painel.json inteiro."""

    __tablename__ = "execucoes_modelo"
    __table_args__ = (Index("ix_execucoes_modelo_iniciada_em", "iniciada_em"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    iniciada_em: Mapped[datetime] = mapped_column(
        DataHora, server_default=func.now()
    )
    finalizada_em: Mapped[datetime | None] = mapped_column(DataHora)
    versao_modelo: Mapped[str | None] = mapped_column(String(60))
    # Nula quando a tentativa falhou antes de saber o nível (ex.: ANA fora do ar).
    regua_m: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    fonte_regua: Mapped[str | None] = mapped_column(String(200))
    # Régua da leitura (porto, eclusa ou laranjal) e horário da MEDIÇÃO, não da execução.
    referencia: Mapped[str | None] = mapped_column(String(20))
    regua_medida_em: Mapped[datetime | None] = mapped_column(DataHora)
    qualidade_regua: Mapped[str | None] = mapped_column(String(20))
    # Etapa em que falhou: aquisicao, meteorologia, inferencia, exportacao ou importacao.
    etapa_erro: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[StatusExecucao] = mapped_column(Enum(StatusExecucao, name="status_execucao"))
    mensagem: Mapped[str | None] = mapped_column(Text)
    previsao_tempo_baixada_em: Mapped[datetime | None] = mapped_column(DataHora)
    # ~30 KB: só é carregado quando pedido (GET /execucoes/{id}/painel). Nulo depois da limpeza.
    painel: Mapped[dict | None] = deferred(mapped_column(Json))
    # Números principais, guardados pelo limpar_banco.py antes de apagar as previsões antigas.
    resumo: Mapped[dict | None] = mapped_column(Json)
    limpa_em: Mapped[datetime | None] = mapped_column(DataHora)
