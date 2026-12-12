import enum
from datetime import datetime
from decimal import Decimal

from geoalchemy2 import Geometry
from sqlalchemy import DateTime, Enum, ForeignKey, Index, Numeric, false, func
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


class OrigemPrevisao(str, enum.Enum):
    cenario_cotas = "cenario_cotas"  # seed_previsao: cotas do Decreto 7.072/2025
    modelo_mare = "modelo_mare"  # importar_motor: saída do modelo MARÉ (backend/ML)


class Previsao(Base):
    __tablename__ = "previsoes"
    __table_args__ = (Index("ix_previsoes_execucao_id", "execucao_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    horizonte_horas: Mapped[int]
    nivel_canal_m: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    nivel_min_m: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    nivel_max_m: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    cenario_dique: Mapped[CenarioDique] = mapped_column(Enum(CenarioDique, name="cenario_dique"))
    domicilios_atingidos: Mapped[int | None]
    entradas: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[StatusPrevisao] = mapped_column(
        Enum(StatusPrevisao, name="status_previsao"), default=StatusPrevisao.pendente
    )
    previsao_origem_id: Mapped[int | None] = mapped_column(ForeignKey("previsoes.id"))
    origem: Mapped[OrigemPrevisao] = mapped_column(
        Enum(OrigemPrevisao, name="origem_previsao"),
        default=OrigemPrevisao.cenario_cotas,
        server_default=OrigemPrevisao.cenario_cotas.value,
    )
    execucao_id: Mapped[int | None] = mapped_column(
        ForeignKey("execucoes_modelo.id", name="fk_previsoes_execucao_id_execucoes_modelo")
    )
    horizonte_dias: Mapped[int | None]  # 0 a 3 no modelo MARÉ
    simulacao: Mapped[bool] = mapped_column(default=False, server_default=false())

    areas: Mapped[list["PrevisaoArea"]] = relationship(
        back_populates="previsao", cascade="all, delete-orphan"
    )
    # Previsões do MARÉ: as áreas vêm das manchas reaproveitáveis (tabela previsoes_manchas).
    manchas: Mapped[list["Mancha"]] = relationship(  # noqa: F821
        secondary="previsoes_manchas", order_by="Mancha.id", viewonly=True
    )

    @property
    def areas_resumidas(self) -> list:
        """Áreas (id e ação) para a API: das manchas no MARÉ, de previsoes_areas nas demais."""
        return self.manchas if self.origem == OrigemPrevisao.modelo_mare else self.areas


class PrevisaoArea(Base):
    __tablename__ = "previsoes_areas"

    id: Mapped[int] = mapped_column(primary_key=True)
    previsao_id: Mapped[int] = mapped_column(ForeignKey("previsoes.id", ondelete="CASCADE"))
    acao: Mapped[Acao] = mapped_column(Enum(Acao, name="acao_alerta"))
    geom = mapped_column(Geometry("MULTIPOLYGON", srid=4326))

    previsao: Mapped[Previsao] = relationship(back_populates="areas")