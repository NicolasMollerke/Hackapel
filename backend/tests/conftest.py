"""Testes da API sem banco: get_db é trocado por uma sessão falsa e as consultas pelos
repositórios são substituídas (monkeypatch) por dados em memória."""

import os
import sys
from pathlib import Path

# A API só precisa de uma URL para carregar; nada aqui conecta no banco.
if not os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = "postgresql+psycopg://teste:teste@localhost:5432/teste"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config.database import get_db  # noqa: E402
from app.main import app  # noqa: E402


class SessaoFalsa:
    """O mínimo de Session que as rotas usam: get, add, commit, rollback e refresh."""

    def __init__(self):
        self.objetos: dict[tuple[type, int], object] = {}
        self.adicionados: list = []
        self.commits = 0
        self.falhar_commit: Exception | None = None

    def guardar(self, *objetos):
        for o in objetos:
            self.objetos[(type(o), o.id)] = o

    def get(self, modelo, chave):
        return self.objetos.get((modelo, chave))

    def add(self, objeto):
        self.adicionados.append(objeto)

    def commit(self):
        if self.falhar_commit:
            raise self.falhar_commit
        self.commits += 1
        for i, o in enumerate(self.adicionados, start=1):
            if getattr(o, "id", None) is None:
                o.id = 100 + i

    def rollback(self):
        self.adicionados.clear()

    def refresh(self, objeto):
        from datetime import datetime, timezone

        if hasattr(objeto, "revisada_em") and objeto.revisada_em is None:
            objeto.revisada_em = datetime.now(timezone.utc)


@pytest.fixture
def db():
    return SessaoFalsa()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()
