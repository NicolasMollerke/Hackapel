from geoalchemy2 import Geometry
from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.config.database import Base


class Microrregiao(Base):
    """Microrregiões de Pelotas (seed/microrregioes.geojson)."""

    __tablename__ = "microrregioes"
    __table_args__ = (UniqueConstraint("codigo", name="uq_microrregioes_codigo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome: Mapped[str] = mapped_column(String(120))
    codigo_macro: Mapped[str] = mapped_column(String(10))
    macrorregiao: Mapped[str] = mapped_column(String(80))
    # Pesada: só é lida quando pedida (as consultas usam funções PostGIS sobre ela).
    geom = mapped_column(Geometry("MULTIPOLYGON", srid=4326), nullable=False, deferred=True)
