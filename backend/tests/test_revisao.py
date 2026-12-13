"""Revisão de UMA previsão (banco real) e CORS."""

import importlib

import pytest

APROVAR = {"decisao": "aprovar", "justificativa": "Conferido com a régua de hoje."}


def revisar(api, como, pid, **corpo):
    return api.post(f"/previsoes/{pid}/revisao", json={**APROVAR, **corpo}, headers=como("revisao"))


def test_aprovar_so_a_previsao_escolhida(api, como, previsao):
    d48, a0 = previsao(48, "D"), previsao(0, "A")
    r = revisar(api, como, d48)
    assert r.status_code == 201, r.text
    assert r.json()["status_previsao"] == "aprovada" and r.json()["revisor_nome"] == "Agente de revisão (demo)"
    h = como("consulta")
    assert api.get(f"/previsoes/{a0}", headers=h).json()["status"] == "pendente"
    # Aprovar não publica: nem D em 48 h, nem A em 0 h aparecem para a população.
    assert api.get(f"/previsoes/{d48}/areas").status_code == 404
    assert api.get("/previsoes/atual?cenario_dique=falha&horizonte_dias=2").status_code == 404
    assert api.get("/previsoes/atual").status_code == 404
    assert api.get("/publico/mapa").json()["estado"] == "sem_publicacao"


@pytest.mark.parametrize("troca", [
    {"decisao": "ajustar"},  # ajustar sem nada para mudar
    {"nivel_ajustado_m": 2.4},  # nível só vale para ajustar
    {"justificativa": ""}, {"justificativa": "   "},
    {"decisao": "publicar"},
    {"decisao": "ajustar", "nivel_ajustado_m": 2.3456},
    {"decisao": "ajustar", "cenario": "G"},  # G não tem mapa próprio
    {"decisao": "ajustar", "bombas": 1.5},
])
def test_entrada_invalida(api, como, previsao, troca):
    pid = previsao(24, "D")
    assert revisar(api, como, pid, **troca).status_code == 422
    assert api.get(f"/previsoes/{pid}", headers=como("consulta")).json()["status"] == "pendente"


def test_ja_revisada_409(api, como, previsao):
    pid = previsao(24, "A")
    assert revisar(api, como, pid, decisao="rejeitar").status_code == 201
    r = revisar(api, como, pid)
    assert r.status_code == 409 and r.json()["detail"] == "Esta previsão já foi revisada"
    assert api.get(f"/previsoes/{pid}", headers=como("consulta")).json()["status"] == "rejeitada"


def test_revisao_simultanea(banco, previsao):
    """Duas pessoas abriram a mesma previsão: só a primeira decisão vale."""
    from app.models.agente import Agente
    from app.models.previsao import Previsao
    from app.repositories import revisoes_repositories as repo
    from app.schemas.revisao import RevisaoEntrada

    pid = previsao(24, "B")
    with banco() as s1, banco() as s2:
        p1, p2 = s1.get(Previsao, pid), s2.get(Previsao, pid)
        a1, a2 = s1.get(Agente, 2), s2.get(Agente, 3)
        s2.rollback()  # solta a leitura, mas os objetos de s2 já foram carregados como pendentes
        p2.status, a2.nome  # noqa: B018
        repo.revisar(s1, p1, RevisaoEntrada(**APROVAR), a1)
        with pytest.raises(repo.JaRevisada):
            repo.revisar(s2, p2, RevisaoEntrada(decisao="rejeitar", justificativa="Não confere"), a2)


def test_g_nao_se_revisa_nem_tem_mapa(api, como, previsao):
    pid, h = previsao(48, "G"), como("consulta")
    r = revisar(api, como, pid)
    assert r.status_code == 409 and "faixa entre A e D" in r.json()["detail"]
    j = api.get(f"/previsoes/{pid}", headers=h).json()
    assert j["domicilios_atingidos"] is None and j["domicilios_esperado"] is None  # sem mediana nem média
    assert j["domicilios_p05"] is not None and j["domicilios_p95"] is not None
    assert api.get(f"/previsoes/{pid}/areas", headers=h).json()["features"] == []


def test_previsao_inexistente_404(api, como):
    assert revisar(api, como, 99999).status_code == 404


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
