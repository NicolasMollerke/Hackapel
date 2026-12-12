import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.config.database import Base


class EstacaoNivel(str, enum.Enum):
    canal_sao_goncalo = "canal_sao_goncalo"
    lagoa_dos_patos = "lagoa_dos_patos"
    arroio_pelotas = "arroio_pelotas"


class LeituraNivel(Base):
    """Medições de nível da água por estação."""

    __tablename__ = "leituras_nivel"
    __table_args__ = (Index("ix_leituras_nivel_estacao_medido_em", "estacao", "medido_em"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    estacao: Mapped[EstacaoNivel] = mapped_column(Enum(EstacaoNivel, name="estacao_nivel"))
    nivel_m: Mapped[Decimal] = mapped_column(Numeric(4, 2))
    medido_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fonte: Mapped[str] = mapped_column(String(120))
    observacao: Mapped[str | None] = mapped_column(Text)
