"""Avisos: rascunho, publicação com confirmação, encerramento e áreas sugeridas (banco real)."""

import pytest

ALERTA = {
    "titulo": "Preparar saída – Laranjal e Porto",
    "mensagem": "Com a régua em 2,60 m, há risco de alagamento nas áreas baixas.",
    "orientacoes": ["Separe documentos e remédios", "  "],
    "acao": "preparar_saida",
    "microrregiao_ids": [1, 2, 2],
    "vigencia_horas": 24,
    "justificativa": "Vistoria de campo às 18h.",
}
SIM = {"confirmar": True}


@pytest.fixture
def rascunho(api, como):
    r = api.post("/alertas", json=ALERTA, headers=como("revisao"))
    assert r.status_code == 201, r.text
    return r.json()


def test_rascunho_nao_aparece_para_a_populacao(api, como, rascunho):
    assert rascunho["rascunho"] is True and rascunho["tipo"] == "alerta_cheia"
    assert rascunho["orientacoes"] == ["Separe documentos e remédios"]
    assert [m["id"] for m in rascunho["microrregioes"]] == [1, 2]
    assert rascunho["autor_nome"] == "Agente de revisão (demo)"  # da sessão, não do formulário
    assert api.get("/alertas").json() == []
    assert api.get(f"/alertas/{rascunho['id']}").status_code == 404
    assert [a["id"] for a in api.get("/central/alertas", headers=como("consulta")).json()] == [rascunho["id"]]


def test_publicar_pede_confirmacao_e_perfil(api, como, rascunho):
    url = f"/alertas/{rascunho['id']}/publicar"
    assert api.post(url, json=SIM).status_code == 401
    assert api.post(url, json=SIM, headers=como("revisao")).status_code == 403
    assert api.post(url, json={}, headers=como("publicacao")).status_code == 422
    r = api.post(url, json=SIM, headers=como("publicacao"))
    assert r.status_code == 200, r.text
    assert r.json()["envio"]["simulado"] is True and r.json()["rascunho"] is False
    publico = api.get("/alertas?em_vigor=true").json()
    assert [a["id"] for a in publico] == [rascunho["id"]]
    assert not {"justificativa", "autor_nome", "envio"} & set(publico[0])
    assert api.post(url, json=SIM, headers=como("publicacao")).status_code == 409  # sem publicação dupla
    assert api.put(f"/alertas/{rascunho['id']}", json=ALERTA, headers=como("revisao")).status_code == 409


def test_editar_e_descartar_rascunho(api, como, rascunho):
    url = f"/alertas/{rascunho['id']}"
    r = api.put(url, json={**ALERTA, "titulo": "Novo", "microrregiao_ids": [2, 3], "vigencia_horas": None},
                headers=como("revisao"))
    assert r.status_code == 200, r.text
    assert r.json()["titulo"] == "Novo" and r.json()["expira_em"] is None
    assert [m["id"] for m in r.json()["microrregioes"]] == [2, 3]
    assert api.post(f"{url}/encerrar", headers=como("publicacao")).status_code == 409
    assert api.delete(url, headers=como("revisao")).status_code == 204
    assert api.get("/central/alertas", headers=como("consulta")).json() == []


@pytest.mark.parametrize("troca", [
    {"titulo": "   "}, {"mensagem": ""}, {"microrregiao_ids": []}, {"acao": "normal"}, {"vigencia_horas": 0},
    {"titulo": None}, {"justificativa": "  "},  # aviso manual sem justificativa
])
def test_entrada_invalida(api, como, troca):
    assert api.post("/alertas", json={**ALERTA, **troca}, headers=como("revisao")).status_code == 422
    assert api.get("/central/alertas", headers=como("consulta")).json() == []


def test_microrregiao_inexistente(api, como):
    r = api.post("/alertas", json={**ALERTA, "microrregiao_ids": [1, 9999]}, headers=como("revisao"))
    assert r.status_code == 422 and r.json()["detail"] == "Microrregiões inexistentes: 9999"


def test_sugestoes_so_de_previsao_aprovada(api, como, previsao):
    pid, h = previsao(72, "F"), como("revisao")
    url = f"/alertas/areas-sugeridas?previsao_id={pid}"
    assert api.get(url).status_code == 401
    assert api.get(url, headers=h).status_code == 409  # pendente
    assert api.post("/alertas", json={**ALERTA, "previsao_id": pid}, headers=h).status_code == 409
    api.post(f"/previsoes/{pid}/revisao", json={"decisao": "aprovar", "justificativa": "Conferido"}, headers=h)
    areas = api.get(url, headers=h).json()
    assert areas and areas[0]["area_atingida_m2"] >= 2000
    r = api.post("/alertas", json={**ALERTA, "previsao_id": pid, "justificativa": None,
                                   "microrregiao_ids": [areas[0]["id"]]}, headers=h)
    assert r.status_code == 201 and r.json()["origem"] == "previsao_aprovada"
    # Rejeitada também não sugere nada.
    outra = previsao(72, "D")
    api.post(f"/previsoes/{outra}/revisao", json={"decisao": "rejeitar", "justificativa": "Não confere"}, headers=h)
    assert api.get(f"/alertas/areas-sugeridas?previsao_id={outra}", headers=h).status_code == 409
    assert api.get("/alertas/areas-sugeridas?previsao_id=999999", headers=h).status_code == 404


def test_encerrar(api, como, rascunho):
    h, url = como("publicacao"), f"/alertas/{rascunho['id']}"
    api.post(f"{url}/publicar", json=SIM, headers=h)
    situacao = api.get("/situacao").json()
    assert situacao["canal"]["nivel_previsto_m"] is None  # nada publicado no mapa
    r = api.post(f"{url}/encerrar", headers=h)
    assert r.status_code == 200 and r.json()["encerrado_por"] == "Agente de publicação (demo)"
    assert api.get("/alertas?em_vigor=true").json() == []
    assert api.post(f"{url}/encerrar", headers=h).status_code == 409
    assert api.post("/alertas/9999/encerrar", headers=h).status_code == 404
