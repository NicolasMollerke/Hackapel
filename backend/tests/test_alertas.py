"""POST /alertas, POST /alertas/{id}/encerrar e GET /alertas/areas-sugeridas."""

from datetime import datetime, timedelta, timezone

import pytest

import dados
from app.models.alerta import Alerta, AlertaMicrorregiao, OrigemAlerta, TipoAlerta
from app.models.microrregiao import Microrregiao
from app.models.previsao import Acao, StatusPrevisao
from app.repositories import alertas_repositories as repo

MICRORREGIOES = {
    1: Microrregiao(id=1, codigo="1.1", nome="Laranjal", codigo_macro="1", macrorregiao="Laranjal"),
    2: Microrregiao(id=2, codigo="2.1", nome="Porto", codigo_macro="2", macrorregiao="Centro"),
}

ALERTA = {
    "titulo": "Preparar saída – Laranjal e Porto",
    "mensagem": "Com a régua em 2,60 m, há risco de alagamento nas áreas baixas.",
    "orientacoes": ["Separe documentos e remédios", "  "],
    "acao": "preparar_saida",
    "microrregiao_ids": [1, 2, 2],
    "vigencia_horas": 24,
}


@pytest.fixture
def banco(db, monkeypatch):
    """Microrregiões 1 e 2 existem; buscar devolve o alerta gravado na sessão falsa."""
    monkeypatch.setattr(repo, "ids_existentes", lambda d, ids: {i for i in ids if i in MICRORREGIOES})

    def buscar(d, alerta_id):
        alerta = next((a for a in db.adicionados if isinstance(a, Alerta) and a.id == alerta_id), None)
        alerta = alerta or db.get(Alerta, alerta_id)
        if alerta is not None:
            for m in alerta.microrregioes:
                m.microrregiao = MICRORREGIOES[m.microrregiao_id]
        return alerta

    monkeypatch.setattr(repo, "buscar", buscar)
    return db


def test_emitir(client, banco):
    r = client.post("/alertas", json=ALERTA)
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["tipo"] == "alerta_cheia" and j["origem"] == "defesa_civil"
    assert j["orientacoes"] == ["Separe documentos e remédios"]
    assert [m["id"] for m in j["microrregioes"]] == [1, 2]
    assert j["acao_mais_grave"] == "preparar_saida" and j["encerrado"] is False
    alerta = banco.adicionados[0]
    assert alerta.expira_em - alerta.publicado_em == timedelta(hours=24)
    assert banco.commits == 1


def test_evacuar_sem_vigencia(client, banco):
    r = client.post("/alertas", json={**ALERTA, "acao": "evacuar", "vigencia_horas": None})
    assert r.status_code == 201, r.text
    assert r.json()["tipo"] == "evacuacao" and r.json()["expira_em"] is None


@pytest.mark.parametrize("corpo", [
    {**ALERTA, "titulo": "   "},
    {**ALERTA, "mensagem": ""},
    {**ALERTA, "microrregiao_ids": []},
    {**ALERTA, "acao": "normal"},
    {**ALERTA, "vigencia_horas": 0},
    {k: v for k, v in ALERTA.items() if k != "titulo"},
])
def test_entrada_invalida(client, banco, corpo):
    assert client.post("/alertas", json=corpo).status_code == 422
    assert banco.commits == 0


def test_microrregiao_inexistente(client, banco):
    r = client.post("/alertas", json={**ALERTA, "microrregiao_ids": [1, 99]})
    assert r.status_code == 422 and r.json()["detail"] == "Microrregiões inexistentes: 99"


def test_previsao_de_referencia(client, banco):
    previsoes = dados.previsoes()
    banco.guardar(*previsoes)
    r = client.post("/alertas", json={**ALERTA, "previsao_id": 10})
    assert r.status_code == 409  # pendente
    previsoes[0].status = StatusPrevisao.aprovada
    r = client.post("/alertas", json={**ALERTA, "previsao_id": 10})
    assert r.status_code == 201, r.text
    assert r.json()["origem"] == "previsao_aprovada" and r.json()["previsao_id"] == 10


def _alerta_gravado(encerrado=False) -> Alerta:
    agora = datetime.now(timezone.utc)
    return Alerta(
        id=7, tipo=TipoAlerta.alerta_cheia, titulo="Atenção", mensagem="Acompanhe a régua.",
        orientacoes=[], abrigo_indicado=None, origem=OrigemAlerta.defesa_civil, previsao_id=None,
        publicado_em=agora, expira_em=None, encerrado=encerrado,
        microrregioes=[AlertaMicrorregiao(microrregiao_id=1, acao=Acao.atencao)],
    )


def test_encerrar(client, banco):
    banco.guardar(_alerta_gravado())
    r = client.post("/alertas/7/encerrar")
    assert r.status_code == 200, r.text
    assert r.json()["encerrado"] is True and banco.commits == 1
    assert client.post("/alertas/7/encerrar").status_code == 409
    assert client.post("/alertas/8/encerrar").status_code == 404


def test_areas_sugeridas(client, banco, monkeypatch):
    banco.guardar(*dados.previsoes())
    monkeypatch.setattr(repo, "areas_sugeridas", lambda d, pid: [
        {"id": 1, "codigo": "1.1", "nome": "Laranjal", "macrorregiao": "Laranjal",
         "acao": Acao.evacuar, "area_atingida_m2": 125000},
    ])
    r = client.get("/alertas/areas-sugeridas?previsao_id=10")
    assert r.status_code == 200 and r.json()[0]["acao"] == "evacuar"
    assert client.get("/alertas/areas-sugeridas?previsao_id=999").status_code == 404
    assert client.get("/alertas/areas-sugeridas").status_code == 422
