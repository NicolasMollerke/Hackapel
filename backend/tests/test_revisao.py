"""POST /previsoes/{id}/revisao e CORS."""

import importlib

import pytest
from sqlalchemy.exc import IntegrityError

import dados
from app.models.previsao import CenarioDique, StatusPrevisao
from app.models.revisao import Revisao

APROVAR = {"decisao": "aprovar", "justificativa": "Conferido com a régua de hoje.",
           "revisor_nome": "Agente da Defesa Civil"}


@pytest.fixture
def previsoes(db):
    lista = dados.previsoes()
    db.guardar(*lista)
    return {p.id: p for p in lista}


def test_aprovar(client, db, previsoes):
    r = client.post("/previsoes/10/revisao", json=APROVAR)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["decisao"] == "aprovar" and j["status_previsao"] == "aprovada"
    assert j["previsao_id"] == 10 and j["revisor_nome"] == "Agente da Defesa Civil"
    assert previsoes[10].status == StatusPrevisao.aprovada
    # Cada previsão é revisada sozinha: o outro cenário do mesmo horizonte continua pendente.
    assert previsoes[11].status == StatusPrevisao.pendente
    assert db.commits == 1 and isinstance(db.adicionados[0], Revisao)


def test_ajustar_e_rejeitar(client, previsoes):
    r = client.post("/previsoes/12/revisao", json={**APROVAR, "decisao": "ajustar",
                                                   "nivel_ajustado_m": 2.4, "cenario_dique": "falha"})
    assert r.status_code == 201, r.text
    assert float(r.json()["nivel_ajustado_m"]) == 2.4 and r.json()["cenario_dique"] == "falha"
    assert previsoes[12].status == StatusPrevisao.ajustada
    r = client.post("/previsoes/13/revisao", json={**APROVAR, "decisao": "rejeitar"})
    assert r.status_code == 201 and previsoes[13].status == StatusPrevisao.rejeitada


@pytest.mark.parametrize("corpo", [
    {**APROVAR, "decisao": "ajustar"},  # ajustar sem nível nem cenário
    {**APROVAR, "nivel_ajustado_m": 2.4},  # nível só vale para ajustar
    {**APROVAR, "justificativa": ""},
    {**APROVAR, "justificativa": "  "},
    {k: v for k, v in APROVAR.items() if k != "revisor_nome"},
    {**APROVAR, "decisao": "publicar"},
    {**APROVAR, "decisao": "ajustar", "nivel_ajustado_m": 2.345},
])
def test_entrada_invalida(client, previsoes, corpo):
    assert client.post("/previsoes/10/revisao", json=corpo).status_code == 422
    assert previsoes[10].status == StatusPrevisao.pendente


def test_ja_revisada_409(client, previsoes):
    assert client.post("/previsoes/10/revisao", json=APROVAR).status_code == 201
    r = client.post("/previsoes/10/revisao", json={**APROVAR, "decisao": "rejeitar"})
    assert r.status_code == 409 and r.json()["detail"] == "Esta previsão já foi revisada"
    assert previsoes[10].status == StatusPrevisao.aprovada


def test_revisao_simultanea_409(client, db, previsoes):
    db.falhar_commit = IntegrityError("INSERT", {}, Exception("duplicate key"))
    assert client.post("/previsoes/10/revisao", json=APROVAR).status_code == 409


def test_previsao_inexistente_404(client, previsoes):
    assert client.post("/previsoes/999/revisao", json=APROVAR).status_code == 404


def test_cenario_enum(previsoes):
    assert previsoes[11].cenario_dique == CenarioDique.falha


def test_cors_origem_de_producao(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://painel.exemplo.org/, https://outro.exemplo.org")
    import app.main

    from fastapi.testclient import TestClient

    modulo = importlib.reload(app.main)
    try:
        c = TestClient(modulo.app)
        for origem in ("https://painel.exemplo.org", "https://outro.exemplo.org", "http://localhost:5173"):
            r = c.options("/health", headers={"Origin": origem, "Access-Control-Request-Method": "GET"})
            assert r.headers.get("access-control-allow-origin") == origem
        r = c.options("/health", headers={"Origin": "https://intruso.org", "Access-Control-Request-Method": "GET"})
        assert "access-control-allow-origin" not in r.headers
    finally:
        monkeypatch.delenv("CORS_ORIGINS")
        importlib.reload(app.main)
