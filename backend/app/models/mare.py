"""Saídas do modelo MARÉ guardadas por execução ou por previsão."""

import enum
from datetime import date, datetime
from decimal import Decimal

from geoalchemy2 import Geometry
from sqlalchemy import (
    Column, Date, Enum, ForeignKey, Index, Numeric, String, Table, Text, func, text,
)
from sqlalchemy.orm import Mapped, deferred, mapped_column

from app.config.database import Base
from app.config.tipos import DataHora, Json
from app.models.previsao import Acao, CenarioDique


class NivelAlertaTempo(str, enum.Enum):
    verde = "verde"
    amarelo = "amarelo"
    laranja = "laranja"
    vermelho = "vermelho"


class ImpactoBairro(Base):
    """Domicílios atingidos por bairro no nível central de uma previsão (cenarios_por_bairro.csv)."""

    __tablename__ = "impactos_bairro"
    __table_args__ = (Index("ix_impactos_bairro_previsao_id", "previsao_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    previsao_id: Mapped[int] = mapped_column(
        ForeignKey("previsoes.id", name="fk_impactos_bairro_previsao_id_previsoes", ondelete="CASCADE")
    )
    bairro: Mapped[str] = mapped_column(String(120))  # como vem do modelo
    domicilios: Mapped[int]
    prof_media_m: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))


class AlertaTempo(Base):
    """Alertas de tempo severo dos próximos 7 dias (alertas_7dias.csv)."""

    __tablename__ = "alertas_tempo"
    __table_args__ = (Index("ix_alertas_tempo_execucao_id_dia", "execucao_id", "dia"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    execucao_id: Mapped[int] = mapped_column(
        ForeignKey(
            "execucoes_modelo.id", name="fk_alertas_tempo_execucao_id_execucoes_modelo", ondelete="CASCADE"
        )
    )
    dia: Mapped[date] = mapped_column(Date)
    ameaca: Mapped[str] = mapped_column(String(60))  # "Chuva forte", "Ventania", ...
    nivel: Mapped[NivelAlertaTempo] = mapped_column(Enum(NivelAlertaTempo, name="nivel_alerta_tempo"))
    # Depende da ameaça: mm, km/h, °C, horas ou o escore experimental (0 a 1) de trovoada.
    valor: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    detalhe: Mapped[str | None] = mapped_column(Text)


class Mancha(Base):
    """Mancha de alagamento de uma ação, para (versão do modelo, cenário do dique, nível da régua).

    Não depende de chuva nem do dia: é gravada uma vez e reaproveitada pelas previsões.
    No v1, nivel_regua_m fica no passo de 2,5 cm do modelo (K0 + k * STEP em ML/modelo.py).
    No v2, `chave` é o resumo de estação, terreno, cenário, nível (mm), chuva e bombeamento, que
    ficam legíveis em `parametros`. Chaves diferentes nunca dividem geometria.
    """

    __tablename__ = "manchas"
    __table_args__ = (
        # v1: grade de 2,5 cm, sem chave. v2: a chave resume tudo o que muda a geometria.
        Index("uq_manchas_versao_cenario_nivel_acao", "versao_modelo", "cenario_dique", "nivel_regua_m", "acao",
              unique=True, postgresql_where=text("chave IS NULL"), sqlite_where=text("chave IS NULL")),
        Index("uq_manchas_chave_acao", "chave", "acao",
              unique=True, postgresql_where=text("chave IS NOT NULL"), sqlite_where=text("chave IS NOT NULL")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    versao_modelo: Mapped[str] = mapped_column(String(60))
    cenario_dique: Mapped[CenarioDique | None] = mapped_column(
        Enum(CenarioDique, name="cenario_dique", create_type=False)
    )
    cenario: Mapped[str | None] = mapped_column(String(1))
    chave: Mapped[str | None] = mapped_column(String(64))
    parametros: Mapped[dict | None] = mapped_column(Json)
    nivel_regua_m: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    acao: Mapped[Acao] = mapped_column(Enum(Acao, name="acao_alerta", create_type=False))
    # spatial_index=True: o GeoAlchemy cria o índice GiST "idx_manchas_geom".
    # deferred: as listas de previsões só precisam do id e da ação, não do desenho.
    geom = deferred(mapped_column(Geometry("MULTIPOLYGON", srid=4326), nullable=False))
    criada_em: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())


# Ligação previsão do MARÉ -> manchas (uma por ação) do seu nível central e cenário.
previsoes_manchas = Table(
    "previsoes_manchas",
    Base.metadata,
    Column(
        "previsao_id",
        ForeignKey("previsoes.id", name="fk_previsoes_manchas_previsao_id_previsoes", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "mancha_id",
        ForeignKey("manchas.id", name="fk_previsoes_manchas_mancha_id_manchas"),
        primary_key=True,
    ),
    Index("ix_previsoes_manchas_mancha_id", "mancha_id"),
)


class BlocoSuscetibilidade(Base):
    """Blocos de 128 m com a suscetibilidade a alagamento (suscetibilidade_blocos.geojson).

    Não depende de chuva nem da régua: gravado uma vez por versão do modelo.
    """

    __tablename__ = "blocos_suscetibilidade"
    __table_args__ = (Index("ix_blocos_suscetibilidade_versao_modelo", "versao_modelo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    versao_modelo: Mapped[str] = mapped_column(String(60))
    suscetibilidade: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    imoveis: Mapped[int]
    # spatial_index=True: o GeoAlchemy cria o índice GiST "idx_blocos_suscetibilidade_geom".
    geom = mapped_column(Geometry("POLYGON", srid=4326), nullable=False)
