import enum
from datetime import datetime

from sqlalchemy import ARRAY, DateTime, Enum, ForeignKey, String, Text, false, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config.database import Base
from app.models.microrregiao import Microrregiao
from app.models.previsao import Acao


class TipoAlerta(str, enum.Enum):
    evacuacao = "evacuacao"
    alerta_cheia = "alerta_cheia"
    interdicao_via = "interdicao_via"
    abrigo_aberto = "abrigo_aberto"
    informativo = "informativo"


class OrigemAlerta(str, enum.Enum):
    defesa_civil = "defesa_civil"
    previsao_aprovada = "previsao_aprovada"
    demonstracao = "demonstracao"


class Alerta(Base):
    __tablename__ = "alertas"

    id: Mapped[int] = mapped_column(primary_key=True)
    previsao_id: Mapped[int | None] = mapped_column(
        ForeignKey("previsoes.id", name="fk_alertas_previsao_id_previsoes")
    )
    tipo: Mapped[TipoAlerta] = mapped_column(Enum(TipoAlerta, name="tipo_alerta"))
    titulo: Mapped[str] = mapped_column(String(200))
    mensagem: Mapped[str] = mapped_column(Text)
    # Lista "o que fazer" mostrada no app.
    orientacoes: Mapped[list[str]] = mapped_column(
        ARRAY(Text), server_default=text("'{}'::text[]"), default=list
    )
    abrigo_indicado: Mapped[str | None] = mapped_column(String(200))
    origem: Mapped[OrigemAlerta] = mapped_column(Enum(OrigemAlerta, name="origem_alerta"))
    publicado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    expira_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    encerrado: Mapped[bool] = mapped_column(server_default=false(), default=False)

    microrregioes: Mapped[list["AlertaMicrorregiao"]] = relationship(
        back_populates="alerta", cascade="all, delete-orphan", passive_deletes=True
    )


class AlertaMicrorregiao(Base):
    """Microrregiões cobertas por um alerta e a ação recomendada em cada uma."""

    __tablename__ = "alertas_microrregioes"

    alerta_id: Mapped[int] = mapped_column(
        ForeignKey(
            "alertas.id", ondelete="CASCADE", name="fk_alertas_microrregioes_alerta_id_alertas"
        ),
        primary_key=True,
    )
    microrregiao_id: Mapped[int] = mapped_column(
        ForeignKey(
            "microrregioes.id", name="fk_alertas_microrregioes_microrregiao_id_microrregioes"
        ),
        primary_key=True,
        index=True,
    )
    # Tipo acao_alerta já existe no banco (criado com previsoes_areas).
    acao: Mapped[Acao] = mapped_column(Enum(Acao, name="acao_alerta", create_type=False))

    alerta: Mapped[Alerta] = relationship(back_populates="microrregioes")
    microrregiao: Mapped[Microrregiao] = relationship(lazy="joined")
