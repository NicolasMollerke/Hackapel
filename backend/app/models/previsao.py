import enum
from datetime import datetime
from decimal import Decimal

from geoalchemy2 import Geometry
from sqlalchemy import Enum, ForeignKey, Index, Numeric, String, Text, false, func
from sqlalchemy.orm import Mapped, deferred, mapped_column, relationship

from app.config.database import Base
from app.config.tipos import DataHora, Json


class StatusPrevisao(str, enum.Enum):
    pendente = "pendente"
    aprovada = "aprovada"
    ajustada = "ajustada"
    rejeitada = "rejeitada"


class CenarioDique(str, enum.Enum):
    resiste = "resiste"
    falha = "falha"


CENARIOS = {
    "A": "Proteção operando",
    "B": "Proteção parcial",
    "C": "Contenção excedida",
    "D": "Hipótese de falha",
    "E": "Bombas indisponíveis",
    "F": "Cenário composto",
    "G": "Estado desconhecido (faixa de A a D)",
}
# Nomes antigos (v1 e app já instalado): continuam aceitos na API.
DIQUE_PARA_CENARIO = {CenarioDique.resiste: "A", CenarioDique.falha: "D"}
CENARIO_PARA_DIQUE = {v: k for k, v in DIQUE_PARA_CENARIO.items()}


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
    criada_em: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())
    horizonte_horas: Mapped[int]
    # No v2: mediana (P50), P05 e P95 do nível, em milímetros exatos.
    nivel_canal_m: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    nivel_min_m: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    nivel_max_m: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    # Cenário do v2 (A a G). cenario_dique só existe para A (resiste) e D (falha).
    cenario: Mapped[str | None] = mapped_column(String(1))
    cenario_dique: Mapped[CenarioDique | None] = mapped_column(Enum(CenarioDique, name="cenario_dique"))
    domicilios_atingidos: Mapped[int | None]
    entradas: Mapped[dict] = mapped_column(Json, default=dict)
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
    horizonte_dias: Mapped[int | None]  # só quando o horizonte é de dias inteiros
    referencia: Mapped[str | None] = mapped_column(String(20))  # régua do nível
    emitida_em: Mapped[datetime | None] = mapped_column(DataHora)
    alvo_em: Mapped[datetime | None] = mapped_column(DataHora)
    # "distribuicao": rodada com P05/P50/P95. "condicional": impacto de UM nível fixo (ajuste).
    tipo_impacto: Mapped[str] = mapped_column(String(15), default="distribuicao", server_default="distribuicao")
    # domicilios_atingidos é a mediana; a média (valor esperado) fica separada.
    domicilios_p05: Mapped[int | None]
    domicilios_p95: Mapped[int | None]
    domicilios_esperado: Mapped[Decimal | None] = mapped_column(Numeric(10, 1))
    prob_atencao: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    chuva_24h_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 1))
    confiabilidade: Mapped[str | None] = mapped_column(Text)
    # Microrregiões, infraestrutura e notas: só carregado quando pedido.
    detalhes: Mapped[dict | None] = deferred(mapped_column(Json))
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