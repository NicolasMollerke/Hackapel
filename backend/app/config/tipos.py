"""Tipos de coluna que funcionam no PostgreSQL (produção) e no SQLite (demonstração local)."""

from datetime import datetime, timezone

from sqlalchemy import ARRAY, JSON, DateTime, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import TypeDecorator


class DataHora(TypeDecorator):
    """Data e hora com fuso. No SQLite, que não guarda fuso, grava em UTC e devolve em UTC."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect):
        if value is None or dialect.name != "sqlite":
            return value
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect):
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


# JSONB e ARRAY no PostgreSQL; JSON (texto) no SQLite.
Json = JSONB().with_variant(JSON(), "sqlite")
ListaTexto = ARRAY(Text).with_variant(JSON(), "sqlite")
