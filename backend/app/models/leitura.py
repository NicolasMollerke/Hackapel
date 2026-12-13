import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Enum, ForeignKey, Index, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.config.database import Base
from app.config.tipos import DataHora


class EstacaoNivel(str, enum.Enum):
    canal_sao_goncalo = "canal_sao_goncalo"
    lagoa_dos_patos = "lagoa_dos_patos"
    arroio_pelotas = "arroio_pelotas"


class Referencia(str, enum.Enum):
    """Régua em que o nível foi lido. Cada uma tem seu zero: níveis de réguas diferentes não se comparam."""

    porto = "porto"
    eclusa = "eclusa"
    laranjal = "laranjal"


class LeituraNivel(Base):
    """Medições de nível da água por estação."""

    __tablename__ = "leituras_nivel"
    __table_args__ = (Index("ix_leituras_nivel_estacao_medido_em", "estacao", "medido_em"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    estacao: Mapped[EstacaoNivel] = mapped_column(Enum(EstacaoNivel, name="estacao_nivel"))
    nivel_m: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    medido_em: Mapped[datetime] = mapped_column(DataHora)
    fonte: Mapped[str] = mapped_column(String(120))
    observacao: Mapped[str | None] = mapped_column(Text)
    # Régua da medição (Referencia). Nula nas leituras antigas: não dá para saber e não se presume.
    referencia: Mapped[str | None] = mapped_column(String(20))
    recebida_em: Mapped[datetime | None] = mapped_column(DataHora, server_default=func.now())
    # bruta (telemetria da ANA), informada (digitada por um agente) ou suspeita (não usar no modelo).
    qualidade: Mapped[str | None] = mapped_column(String(20))
    # Evita repetir a mesma medição da ANA: "ana:88690050:2026-12-12T21:00".
    chave_origem: Mapped[str | None] = mapped_column(String(120), unique=True)
    agente_id: Mapped[int | None] = mapped_column(
        ForeignKey("agentes.id", name="fk_leituras_nivel_agente_id_agentes")
    )
