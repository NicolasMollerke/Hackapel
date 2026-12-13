import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Enum, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.config.database import Base
from app.config.tipos import DataHora, Json
from app.models.previsao import CenarioDique


class DecisaoRevisao(str, enum.Enum):
    aprovar = "aprovar"
    ajustar = "ajustar"
    rejeitar = "rejeitar"


class Revisao(Base):
    """Decisão da Defesa Civil sobre UMA previsão (cada previsão é revisada uma única vez)."""

    __tablename__ = "revisoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    # unique: uma previsão só tem uma revisão. Sem CASCADE: previsão revisada não é apagada.
    previsao_id: Mapped[int] = mapped_column(
        ForeignKey("previsoes.id", name="fk_revisoes_previsao_id_previsoes"), unique=True
    )
    decisao: Mapped[DecisaoRevisao] = mapped_column(Enum(DecisaoRevisao, name="decisao_revisao"))
    nivel_ajustado_m: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    cenario_dique: Mapped[CenarioDique | None] = mapped_column(
        Enum(CenarioDique, name="cenario_dique", create_type=False)
    )
    cenario: Mapped[str | None] = mapped_column(String(1))  # cenário ajustado (A a F)
    # Versão derivada criada pelo ajuste, já recalculada, e as diferenças para a original.
    previsao_derivada_id: Mapped[int | None] = mapped_column(
        ForeignKey("previsoes.id", name="fk_revisoes_previsao_derivada_id_previsoes")
    )
    diferencas: Mapped[dict | None] = mapped_column(Json)
    agente_id: Mapped[int | None] = mapped_column(ForeignKey("agentes.id", name="fk_revisoes_agente_id_agentes"))
    justificativa: Mapped[str] = mapped_column(Text)
    revisor_nome: Mapped[str] = mapped_column(String(120))
    revisada_em: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())
