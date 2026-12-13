"""Cadeia de migrations, sem banco: o SQL gerado para o PostgreSQL cobre os models e tem volta."""

import io
import re
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

import app.models  # noqa: F401
from app.config.database import Base

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture
def config(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://teste:teste@localhost:1/teste")
    saida = io.StringIO()
    c = Config(str(RAIZ / "alembic.ini"), output_buffer=saida)
    c.set_main_option("script_location", str(RAIZ / "migrations"))
    return c, saida


def test_um_unico_head(config):
    assert len(ScriptDirectory.from_config(config[0]).get_heads()) == 1


def test_sql_cobre_todas_as_tabelas_e_colunas(config):
    c, saida = config
    command.upgrade(c, "head", sql=True)
    sql = saida.getvalue()
    for tabela in Base.metadata.sorted_tables:
        corpo = re.search(rf"CREATE TABLE {tabela.name} \((.*?)\n\);", sql, re.S)
        assert corpo, f"tabela sem migration: {tabela.name}"
        depois = " ".join(re.findall(rf"ALTER TABLE {tabela.name} ADD COLUMN (\w+)", sql))
        for coluna in tabela.columns:
            assert re.search(rf"^\s*{coluna.name} ", corpo[1], re.M) or coluna.name in depois.split(), (
                f"coluna sem migration: {tabela.name}.{coluna.name}")


def test_todas_tem_volta(config):
    c, saida = config
    command.downgrade(c, "head:base", sql=True)
    sql = saida.getvalue()
    for tabela in Base.metadata.sorted_tables:
        assert f"DROP TABLE {tabela.name};" in sql, tabela.name
