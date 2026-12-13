"""Fase 9: clique duplo, envio repetido e duas pessoas gravando a mesma coisa na central."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from app.models.agente import EventoAuditoria

ABRIGO = {"nome": "Abrigo de teste", "endereco": "Rua de teste, 1", "situacao": "aberto", "capacidade": 50,
          "lat": -31.764, "lon": -52.339}


@pytest.fixture(autouse=True)
def demo(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "1")


@pytest.fixture
def abrigo(api, como):
    return api.post("/abrigos", json=ABRIGO, headers=como("revisao")).json()


def _com_chave(como, chave, perfil="revisao"):
    return {**como(perfil), "Idempotency-Key": chave}


# ---- Envio repetido com a mesma chave: grava uma vez só


def test_ocupacao_repetida_com_a_mesma_chave_soma_uma_vez(api, como, abrigo):
    """Antes: o segundo envio (clique duplo, resposta perdida) somava as pessoas de novo."""
    caminho, corpo = f"/abrigos/{abrigo['id']}/ocupacao", {"variacao": 3, "motivo": "chegada"}
    a = api.post(caminho, json=corpo, headers=_com_chave(como, "ocupacao-0001"))
    b = api.post(caminho, json=corpo, headers=_com_chave(como, "ocupacao-0001"))
    assert (a.status_code, b.status_code) == (200, 200) and a.json() == b.json()
    assert b.headers.get("Idempotent-Replayed") == "true"
    assert api.get("/abrigos", headers=como("consulta")).json()[0]["ocupacao"] == 3


def test_mesma_chave_ao_mesmo_tempo_grava_uma_vez(api, como, abrigo):
    caminho, corpo = f"/abrigos/{abrigo['id']}/ocupacao", {"variacao": 2, "motivo": "chegada"}
    with ThreadPoolExecutor(6) as p:
        codigos = list(p.map(lambda _: api.post(caminho, json=corpo, headers=_com_chave(como, "simultaneo-01")).status_code, range(6)))
    assert set(codigos) == {200}
    assert api.get("/abrigos", headers=como("consulta")).json()[0]["ocupacao"] == 2


def test_mesma_chave_com_outro_conteudo_e_recusada(api, como, abrigo):
    caminho = f"/abrigos/{abrigo['id']}/ocupacao"
    api.post(caminho, json={"variacao": 1, "motivo": "chegada"}, headers=_com_chave(como, "chave-reusada"))
    r = api.post(caminho, json={"variacao": 5, "motivo": "chegada"}, headers=_com_chave(como, "chave-reusada"))
    assert r.status_code == 422


def test_erro_nao_fica_guardado(api, como, abrigo):
    """Um 409 (sem vagas) pode ser tentado de novo com a mesma chave depois que a situação mudar."""
    caminho, h = f"/abrigos/{abrigo['id']}/ocupacao", _com_chave(como, "depois-do-erro")
    assert api.post(caminho, json={"variacao": -1, "motivo": "saída"}, headers=h).status_code == 409
    api.post(caminho, json={"variacao": 1, "motivo": "chegada"}, headers=como("revisao"))
    assert api.post(caminho, json={"variacao": -1, "motivo": "saída"}, headers=h).status_code == 200


@pytest.mark.parametrize("caminho,corpo", [
    ("/voluntarios", {"nome": "Ana", "dirige": True}),
    ("/ocorrencias", {"tipo": "alagamento", "descricao": "Rua cheia", "criada_em": "2026-12-13T10:00:00+00:00"}),
    ("/regua", {"nivel_m": "2.10", "referencia": "eclusa", "fonte": "Leitura de campo"}),
    ("/alertas", {"titulo": "Atenção", "mensagem": "Acompanhe.", "acao": "atencao", "microrregiao_ids": [1],
                  "justificativa": "Vistoria"}),
])
def test_criar_duas_vezes_com_a_mesma_chave_cria_um(api, como, caminho, corpo, banco):
    h = _com_chave(como, f"criar{caminho.replace('/', '-')}-1")
    a, b = api.post(caminho, json=corpo, headers=h), api.post(caminho, json=corpo, headers=h)
    assert a.status_code == 201, a.text
    assert b.status_code == 201 and a.json()["id"] == b.json()["id"]


def test_movimento_de_estoque_repetido_lanca_uma_vez(api, como, abrigo):
    item = api.post("/estoque", json={"abrigo_id": abrigo["id"], "nome": "Água", "unidade": "L"}, headers=como("revisao")).json()
    h = _com_chave(como, "doacao-agua-1")
    for _ in range(3):
        api.post(f"/estoque/{item['id']}/movimentos", json={"tipo": "doacao", "quantidade": 10}, headers=h)
    assert api.get("/estoque", headers=como("consulta")).json()[0]["quantidade"] == 10


def test_chave_de_outra_pessoa_nao_devolve_a_resposta_dela(api, como, abrigo):
    caminho, corpo = f"/abrigos/{abrigo['id']}/ocupacao", {"variacao": 1, "motivo": "chegada"}
    api.post(caminho, json=corpo, headers=_com_chave(como, "mesma-chave-01", "revisao"))
    r = api.post(caminho, json=corpo, headers=_com_chave(como, "mesma-chave-01", "admin"))
    assert "Idempotent-Replayed" not in r.headers
    assert api.get("/abrigos", headers=como("consulta")).json()[0]["ocupacao"] == 2


# ---- Duas pessoas no mesmo registro


def test_duas_pessoas_editando_o_mesmo_abrigo(api, como, abrigo):
    """Antes: a segunda gravação apagava a primeira sem aviso."""
    h = como("revisao")
    versao = abrigo["atualizado_em"]
    a = api.put(f"/abrigos/{abrigo['id']}", json={**ABRIGO, "capacidade": 60}, headers={**h, "If-Match": versao})
    assert a.status_code == 200
    b = api.put(f"/abrigos/{abrigo['id']}", json={**ABRIGO, "capacidade": 40}, headers={**h, "If-Match": versao})
    assert b.status_code == 412 and "mudou" in b.json()["detail"]
    assert api.get("/abrigos", headers=h).json()[0]["capacidade"] == 60


def test_retirar_o_mapa_duas_vezes_ao_mesmo_tempo_grava_uma(banco, api, como, previsao):
    """Duas sessões leram a publicação antes de qualquer uma gravar: só a primeira retira."""
    from app.models.agente import Agente
    from app.models.publicacao import Publicacao
    from app.repositories import publicacoes_repositories as repo

    pid = previsao(24, "A")
    api.post(f"/previsoes/{pid}/revisao", json={"decisao": "aprovar", "justificativa": "Conferido"}, headers=como("revisao"))
    pub = api.post("/publicacoes", json={"previsao_id": pid, "justificativa": "Teste", "validade_horas": 12, "confirmar": True},
                   headers=como("publicacao"))
    assert pub.status_code == 201, pub.text
    pub = pub.json()
    with banco() as a, banco() as b:
        pa, pb = a.get(Publicacao, pub["id"]), b.get(Publicacao, pub["id"])
        quem_a, quem_b = a.query(Agente).first(), b.query(Agente).first()
        repo.retirar(a, pa, quem_a, "baixou", False)
        with pytest.raises(repo.NaoPublicavel):
            repo.retirar(b, pb, quem_b, "baixou", False)
    with banco() as db:
        assert db.query(EventoAuditoria).filter_by(acao="mapa_retirado").count() == 1


def test_encerrar_aviso_duas_vezes_ao_mesmo_tempo_grava_uma(banco, api, como):
    from app.models.agente import Agente
    from app.models.alerta import Alerta
    from app.repositories import alertas_repositories as repo

    aviso = api.post("/alertas", headers=como("revisao"), json={
        "titulo": "Atenção", "mensagem": "Acompanhe.", "acao": "atencao", "microrregiao_ids": [1], "justificativa": "x"}).json()
    api.post(f"/alertas/{aviso['id']}/publicar", json={"confirmar": True}, headers=como("publicacao"))
    with banco() as a, banco() as b:
        xa, xb = a.get(Alerta, aviso["id"]), b.get(Alerta, aviso["id"])
        quem_a, quem_b = a.query(Agente).first(), b.query(Agente).first()
        repo.encerrar(a, xa, quem_a)
        with pytest.raises(repo.JaEncerrado):
            repo.encerrar(b, xb, quem_b)
    with banco() as db:
        assert db.query(EventoAuditoria).filter_by(acao="aviso_encerrado").count() == 1


# ---- Listas e textos sem tamanho


@pytest.mark.parametrize("troca", [{"recursos": ["x" * 500]}, {"necessidades": ["a"] * 21}])
def test_listas_do_abrigo_tem_limite(api, como, troca):
    assert api.post("/abrigos", json={**ABRIGO, **troca}, headers=como("revisao")).status_code == 422


def test_habilidades_tem_limite(api, como):
    r = api.post("/voluntarios", json={"nome": "Ana", "habilidades": ["x" * 500]}, headers=como("revisao"))
    assert r.status_code == 422


def test_abrigo_fora_da_regiao_e_recusado(api, como):
    assert api.post("/abrigos", json={**ABRIGO, "lat": -23.55, "lon": -46.63}, headers=como("revisao")).status_code == 422


def test_orientacao_do_aviso_tem_limite(api, como):
    aviso = {"titulo": "Atenção", "mensagem": "Acompanhe.", "acao": "atencao", "microrregiao_ids": [1],
             "justificativa": "Vistoria", "orientacoes": ["x" * 5000]}
    assert api.post("/alertas", json=aviso, headers=como("revisao")).status_code == 422
