import enum
from datetime import datetime
from decimal import Decimal

from geoalchemy2 import Geometry
from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config.database import Base


class StatusPrevisao(str, enum.Enum):
    pendente = "pendente"
    aprovada = "aprovada"
    ajustada = "ajustada"
    rejeitada = "rejeitada"


class CenarioDique(str, enum.Enum):
    resiste = "resiste"
    falha = "falha"


class Acao(str, enum.Enum):
    atencao = "atencao"
    preparar_saida = "preparar_saida"
    evacuar = "evacuar"


class Previsao(Base):
    __tablename__ = "previsoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    horizonte_horas: Mapped[int]
    nivel_canal_m: Mapped[Decimal] = mapped_column(Numeric(4, 2))
    nivel_min_m: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    nivel_max_m: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    cenario_dique: Mapped[CenarioDique] = mapped_column(Enum(CenarioDique, name="cenario_dique"))
    domicilios_atingidos: Mapped[int | None]
    entradas: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[StatusPrevisao] = mapped_column(
        Enum(StatusPrevisao, name="status_previsao"), default=StatusPrevisao.pendente
    )
    previsao_origem_id: Mapped[int | None] = mapped_column(ForeignKey("previsoes.id"))

    areas: Mapped[list["PrevisaoArea"]] = relationship(
        back_populates="previsao", cascade="all, delete-orphan"
    )


class PrevisaoArea(Base):
    __tablename__ = "previsoes_areas"

    id: Mapped[int] = mapped_column(primary_key=True)
    previsao_id: Mapped[int] = mapped_column(ForeignKey("previsoes.id", ondelete="CASCADE"))
    acao: Mapped[Acao] = mapped_column(Enum(Acao, name="acao_alerta"))
    geom = mapped_column(Geometry("MULTIPOLYGON", srid=4326))

    previsao: Mapped[Previsao] = relationship(back_populates="areas")