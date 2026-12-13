"""O que o servidor consegue fazer, e o motivo claro quando um ajuste não é possível."""

import pytest

from app.models.previsao import Previsao
from app.services import motor


@pytest.fixture(autouse=True)
def sem_cache(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "1")
    limpar = motor.motivo_indisponivel.cache_clear
    limpar()
    yield
    limpar()


def _proibido(*_):
    raise AssertionError("não devia calcular")


def test_servidor_sem_o_modelo_avisa_sem_tentar_calcular(api, como, monkeypatch, tmp_path):
    monkeypatch.setattr(motor, "PASTA_V2", tmp_path)
    monkeypatch.setattr(motor, "_executar", _proibido)
    r = api.get("/capacidades", headers=como("consulta")).json()
    assert r["ajuste"] == {"disponivel": False, "motivo": "Este servidor não calcula ajustes: use a central local"}
    assert r["treino"] == {"disponivel": False, "motivo": "Treino disponível só na central local"}
    assert not r["rodar_modelo"]["disponivel"] and "arquivos" in r["detalhe"]


def test_servidor_com_o_modelo(api, como, monkeypatch):
    monkeypatch.setattr(motor, "motivo_indisponivel", lambda: None)
    monkeypatch.setattr(motor, "_executar", _proibido)
    r = api.get("/capacidades", headers=como("consulta")).json()
    assert r["ajuste"] == {"disponivel": True, "motivo": None}


def test_capacidades_exigem_sessao(api):
    assert api.get("/capacidades").status_code == 401


def _previsao(banco, cenario, **campos):
    with banco() as db:
        p = db.query(Previsao).filter_by(cenario=cenario, horizonte_horas=24).one()
        for campo, valor in campos.items():
            setattr(p, campo, valor)
        db.commit()
        return p.id


@pytest.mark.parametrize("cenario, campos, trecho", [
    ("D", {"referencia": None}, "rodada antiga, anterior à atualização: rode o modelo de novo"),
    ("G", {}, "G não tem mapa próprio: escolha A a F"),
])
def test_motivo_de_cada_previsao_sem_ajuste(api, como, banco, monkeypatch, cenario, campos, trecho):
    monkeypatch.setattr(motor, "_executar", _proibido)
    r = api.post(f"/previsoes/{_previsao(banco, cenario, **campos)}/ajuste/previa", json={"nivel_ajustado_m": 1.5},
                 headers=como("revisao"))
    assert r.status_code == 409 and trecho in r.json()["detail"]


@pytest.mark.parametrize("decisao, status", [("aprovar", "aprovada"), ("rejeitar", "rejeitada")])
def test_previsao_antiga_ainda_pode_ser_aprovada_ou_rejeitada(api, como, banco, decisao, status):
    r = api.post(f"/previsoes/{_previsao(banco, 'D', referencia=None)}/revisao",
                 json={"decisao": decisao, "justificativa": "conferida em campo"}, headers=como("revisao"))
    assert r.status_code == 201 and r.json()["status_previsao"] == status
