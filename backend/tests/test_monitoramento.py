"""Diques, régua, camadas e faixas (P1)."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.models.execucao import ExecucaoModelo
from app.models.leitura import EstacaoNivel, LeituraNivel
from app.services import protecao

AGORA = datetime.now(timezone.utc)
DIQUE = {"diques": "parcial", "bombas_fracao": 0.5, "fonte": "Vistoria no dique da Ceval",
         "registrado_em": AGORA.isoformat(), "validade_h": 6}


def test_sem_registro_o_estado_e_desconhecido(api, como):
    v = api.get("/diques", headers=como("consulta")).json()["vigente"]
    assert (v["diques"], v["cenario"], v["registro_id"]) == ("desconhecido", "G", None)


def test_estado_informado_vale_ate_vencer(api, como, banco):
    r = api.post("/diques", json=DIQUE, headers=como("revisao"))
    assert r.status_code == 201, r.text
    v = api.get("/diques", headers=como("consulta")).json()["vigente"]
    assert (v["diques"], v["cenario"], v["bombas_fracao_disponivel"]) == ("parcial", "B", 0.5)
    with banco() as db:
        depois = protecao.vigente(db, AGORA + timedelta(hours=7))
    assert depois["diques"] == "desconhecido" and "vencida" in depois["avisos"][0]


def test_simulacao_nao_vira_estado_vigente(api, como, banco):
    api.post("/diques", json={**DIQUE, "diques": "falha_informada", "simulado": True}, headers=como("revisao"))
    d = api.get("/diques", headers=como("consulta")).json()
    assert d["vigente"]["diques"] == "desconhecido" and d["historico"][0]["simulado"]
    with banco() as db:
        assert protecao.para_modelo(protecao.ultimo_real(db)) == {"diques": "desconhecido"}


@pytest.mark.parametrize("troca", [{"fonte": ""}, {"registrado_em": "2026-12-12T10:00:00"}, {"bombas_fracao": 1.2},
                                   {"registrado_em": (AGORA + timedelta(hours=2)).isoformat()}])
def test_registro_sem_procedencia_e_recusado(api, como, troca):
    assert api.post("/diques", json={**DIQUE, **troca}, headers=como("revisao")).status_code == 422


def test_consulta_nao_registra_e_publico_nao_le(api, como):
    assert api.post("/diques", json=DIQUE, headers=como("consulta")).status_code == 403
    assert api.get("/diques").status_code == 401


def _leitura(nivel, quando, referencia="porto", qualidade="informada"):
    return LeituraNivel(estacao=EstacaoNivel.canal_sao_goncalo, nivel_m=Decimal(str(nivel)), medido_em=quando,
                        fonte="teste", referencia=referencia, qualidade=qualidade)


def test_variacoes_so_com_a_mesma_regua_e_medicao_perto(api, como, banco):
    with banco() as db:
        t = AGORA - timedelta(minutes=10)
        db.add_all([_leitura(2.0, t), _leitura(1.8, t - timedelta(hours=1)), _leitura(9, t - timedelta(hours=3), "laranjal"),
                    _leitura(5, t - timedelta(hours=6), qualidade="suspeita"), _leitura(1.5, t - timedelta(hours=24, minutes=20))])
        db.commit()
    v = api.get("/regua/variacoes?referencia=porto", headers=como("consulta")).json()
    assert {x["horas"]: x["variacao_m"] for x in v["variacoes"]} == {1: 0.2, 3: None, 6: None, 12: None, 24: 0.5}


def test_comparacao_usa_so_medicao_posterior_da_mesma_regua(api, como, banco):
    with banco() as db:
        e = db.get(ExecucaoModelo, 1)
        alvo = datetime.fromisoformat(e.resumo["nivel_previsto"][1]["alvo"])  # +1 h
        db.add_all([_leitura(1.10, alvo, "eclusa"), _leitura(3, alvo + timedelta(hours=2), "porto")])
        db.commit()
    pares = api.get("/regua/comparacao?referencia=eclusa", headers=como("consulta")).json()
    um = next(p for p in pares if p["horizonte_horas"] == 1)
    assert um["observado_m"] == 1.1 and um["erro_m"] == round(um["p50"] - 1.1, 3)
    assert all(p["observado_m"] is None for p in pares if p["horizonte_horas"] != 1)
    assert 0 not in {p["horizonte_horas"] for p in pares}


def test_leitura_suspeita_sai_das_contas_e_fica_no_historico(api, como, banco):
    with banco() as db:
        db.add(_leitura(8, AGORA))
        db.commit()
    c = como("revisao")
    ultima = api.get("/regua/variacoes?referencia=porto", headers=c).json()["ultima"]
    assert api.post(f"/leituras/{ultima['id']}/suspeita", json={"motivo": "fora da faixa"}, headers=c).status_code == 200
    assert api.get("/regua/variacoes?referencia=porto", headers=c).json()["ultima"] is None
    assert [x["qualidade"] for x in api.get("/regua/historico?dias=2&referencia=porto").json()] == ["suspeita"]


def test_camadas_tem_2024_e_infraestrutura(api, como):
    c = api.get("/camadas", headers=como("consulta")).json()
    assert set(c["observado_2024"]) == {"prefeitura", "ufpel", "satelite"} and len(c["infraestrutura"]) == 178
    assert api.get("/camadas").status_code == 401


def test_faixas_usam_tres_niveis_do_mesmo_cenario(api, como, previsao, monkeypatch):
    from app.services import motor

    pedidos = []

    def executar(lista):
        pedidos.extend(lista)
        return [{"domicilios": round(p["nivel"] * 100), "microrregioes": [], "infraestrutura": [], "mancha": []} for p in lista]

    monkeypatch.setattr(motor, "_executar", executar)
    f = api.get(f"/previsoes/{previsao(48, 'D')}/faixas", headers=como("consulta")).json()
    assert f["p05"]["nivel_m"] < f["p50"]["nivel_m"] < f["p95"]["nivel_m"]
    assert {p["cenario"] for p in pedidos} == {"D"} and {p["regua"] for p in pedidos} == {"eclusa"}
    assert api.get(f"/previsoes/{previsao(48, 'G')}/faixas", headers=como("consulta")).status_code == 409


def test_rodada_recebe_o_estado_registrado(monkeypatch, tmp_path):
    """rodar_mare entrega ao modelo o que a central registrou, e limpa a variável depois."""
    import json
    import os

    from scripts import rodar_mare

    visto = []
    monkeypatch.setattr(rodar_mare, "estado_protecao_do_banco", lambda: {"diques": "parcial"})
    monkeypatch.setattr(rodar_mare, "PASTAS_CACHE", [])
    monkeypatch.setattr(rodar_mare, "conferir_ambiente_v2", lambda python: None)
    monkeypatch.setattr(rodar_mare, "_rodar_etapa", lambda cmd: (
        visto.append(json.load(open(os.environ["MARE_ESTADO_PROTECAO"]))), (0, ""))[1])
    rodar_mare.rodar_modelo_v2(None)
    assert visto == [{"diques": "parcial"}] * 2 and "MARE_ESTADO_PROTECAO" not in os.environ
