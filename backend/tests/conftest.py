"""Testes da API sem banco: get_db é trocado por uma sessão falsa e as consultas pelos
repositórios são substituídas (monkeypatch) por dados em memória."""

import os
import sys
from pathlib import Path

# A API só precisa de uma URL para carregar; nada aqui conecta no banco.
if not os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = "postgresql+psycopg://teste:teste@localhost:5432/teste"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from datetime import datetime  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config.database import get_db  # noqa: E402
from app.main import app  # noqa: E402


AGORA_RODADA = datetime.fromisoformat("2026-12-12T21:22:45-03:00")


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
    """Sem banco e já com uma agente de administração: a autorização é testada em test_central.py."""
    from app.models.agente import Agente, Perfil
    from app.services import acesso

    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[acesso.agente_opcional] = lambda: Agente(
        id=1, usuario="teste", nome="Agente da Defesa Civil", perfil=Perfil.administracao, ativo=True)
    yield TestClient(app)
    app.dependency_overrides.clear()


# --- Banco de verdade (SQLite) com a rodada salva do MARÉ v2: 9 horizontes x 7 cenários ---


@pytest.fixture(scope="session", autouse=True)
def rodada_salva(tmp_path_factory):
    """Os testes usam sempre a rodada de 12/12/2026 21:22: rodar o modelo troca ML/v2/resultados/app."""
    import tarfile

    from scripts import preparar_demo

    pasta = tmp_path_factory.mktemp("rodada")
    with tarfile.open(Path(__file__).with_name("rodada_salva.tar.gz")) as arquivo:
        arquivo.extractall(pasta, filter="data")
    preparar_demo.SAIDA_V2 = pasta / "app"


@pytest.fixture(scope="session")
def modelo_de_banco(tmp_path_factory, rodada_salva):
    """Preparado uma vez; cada teste usa uma cópia."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.config.database import Base
    from app.config.sqlite_geo import ativar, criar_esquema
    from scripts import importar_motor
    from scripts.preparar_demo import SAIDA_V2, criar_agentes
    from scripts.seed_microrregioes import semear_sqlite

    arquivo = tmp_path_factory.mktemp("banco") / "modelo.sqlite3"
    motor_sql = create_engine(f"sqlite:///{arquivo}")
    ativar(motor_sql)
    criar_esquema(motor_sql, Base)
    with Session(motor_sql) as s:
        semear_sqlite(s)
        criar_agentes(s)
        plano = importar_motor.montar(importar_motor.ler_saida(SAIDA_V2))
        importar_motor.gravar(s, plano, AGORA_RODADA)
        s.commit()
        s.connection().exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)")
    motor_sql.dispose()
    return arquivo


@pytest.fixture
def banco(modelo_de_banco, tmp_path):
    """Fábrica de sessões sobre uma cópia do banco."""
    import shutil

    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.config.sqlite_geo import ativar

    arquivo = tmp_path / "banco.sqlite3"
    shutil.copy(modelo_de_banco, arquivo)
    motor_sql = create_engine(f"sqlite:///{arquivo}")
    ativar(motor_sql)
    yield sessionmaker(motor_sql)
    motor_sql.dispose()


@pytest.fixture
def api(banco):
    """Cliente sem sessão (o público). Use `como(perfil)` para os cabeçalhos de um agente."""
    from app.services import acesso

    def sessao():
        with banco() as s:
            yield s

    from app.services import limite

    acesso._falhas.clear()
    limite.zerar()
    app.dependency_overrides[get_db] = sessao
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def como(api):
    guardados = {}

    def cabecalho(perfil="admin"):
        if perfil not in guardados:
            r = api.post("/sessao", json={"usuario": perfil, "senha": "demo"})
            assert r.status_code == 201, r.text
            guardados[perfil] = {"Authorization": f"Bearer {r.json()['token']}"}
        return guardados[perfil]

    return cabecalho


@pytest.fixture
def previsao(api, como):
    """previsao(horas, cenario) -> id na rodada salva."""
    rodada = api.get("/rodadas/1", headers=como("consulta")).json()
    return lambda h, c: next(x for x in rodada["horizontes"] if x["horizonte_horas"] == h)["cenarios"][c]["previsao_id"]
