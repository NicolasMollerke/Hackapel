"""Operações (P2): SOS idempotente e nunca descartado, ocupação, estoque, transportes, agentes e histórico."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

from app.models.operacoes import Ocorrencia
from app.services import triagem

AGORA = datetime.now(timezone.utc)
SOS = {"chave_cliente": "aparelho-1234567890", "tipo": "socorro", "descricao": "Água subindo, tem um bebê", "pessoas": 3,
       "contato": "53 90000-0000", "lat": -31.7702, "lon": -52.3128, "criada_em": AGORA.isoformat()}
ABRIGO = {"nome": "Abrigo de teste", "endereco": "Rua de teste, 1", "situacao": "aberto", "capacidade": 10,
          "lat": -31.764, "lon": -52.339}


@pytest.fixture(autouse=True)
def demo(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "1")


@pytest.fixture
def abrigo(api, como):
    r = api.post("/abrigos", json=ABRIGO, headers=como("revisao"))
    assert r.status_code == 201, r.text
    return r.json()


def _mudar(api, como, o, **m):
    return api.patch(f"/ocorrencias/{o['id']}", json={"versao": o["versao"], **m}, headers=como("revisao"))


def _ocorrencia(api, como, **troca):
    api.post("/publico/ocorrencias", json={**SOS, **troca})
    chave = troca.get("chave_cliente", SOS["chave_cliente"])
    todas = api.get("/ocorrencias", headers=como("revisao")).json()
    protocolo = api.get(f"/publico/ocorrencias/{chave}").json()["protocolo"]
    return next(o for o in todas if o["id"] == protocolo)


# ---- Recepção


def test_reenviar_nao_duplica_e_preserva_o_primeiro(api, como, banco):
    primeira = api.post("/publico/ocorrencias", json=SOS)
    de_novo = api.post("/publico/ocorrencias", json={**SOS, "descricao": "outro texto"})
    assert (primeira.status_code, de_novo.status_code) == (201, 200)
    assert primeira.json()["protocolo"] == de_novo.json()["protocolo"]
    with banco() as db:
        assert [o.descricao for o in db.query(Ocorrencia)] == [SOS["descricao"]]


def test_envios_simultaneos_geram_um_registro(api, banco):
    with ThreadPoolExecutor(6) as p:
        codigos = list(p.map(lambda _: api.post("/publico/ocorrencias", json=SOS).status_code, range(12)))
    assert codigos.count(201) == 1 and set(codigos) == {200, 201}
    with banco() as db:
        assert db.query(Ocorrencia).count() == 1


def test_fora_da_demonstracao_a_recepcao_vem_desligada(api, monkeypatch):
    monkeypatch.delenv("MODO_DEMO")
    r = api.post("/publico/ocorrencias", json=SOS)
    assert r.status_code == 503 and "199" in r.json()["detail"]


def test_recibo_publico_nao_expoe_dados(api):
    api.post("/publico/ocorrencias", json=SOS)
    recibo = api.get(f"/publico/ocorrencias/{SOS['chave_cliente']}").json()
    assert set(recibo) == {"chave_cliente", "protocolo", "situacao", "recebida_em", "toques"}
    assert api.get("/publico/ocorrencias/outra-chave-qualquer").status_code == 404
    assert api.get("/ocorrencias").status_code == 401


@pytest.mark.parametrize("troca", [{"tipo": "trote"}, {"lon": None}, {"pessoas": 0}, {"chave_cliente": "curta"},
                                   {"criada_em": "2026-12-13T10:00:00"}, {"situacao": "encerrada"}])
def test_entrada_invalida(api, troca):
    assert api.post("/publico/ocorrencias", json={**SOS, **troca}).status_code == 422


def test_relogio_adiantado_do_aparelho_nao_poe_o_pedido_no_futuro(api, como):
    o = _ocorrencia(api, como, criada_em=(AGORA + timedelta(days=2)).isoformat())
    assert o["criada_em"] == o["recebida_em"]


# ---- Triagem


def test_regras_so_aumentam_a_urgencia():
    assert triagem.sugerir("socorro", "está tudo bem, foi engano", None)["prioridade"] == "critica"
    r = triagem.sugerir("relato", "Vizinhos presos no telhado", None)
    assert (r["prioridade"], r["tipo_sugerido"]) == ("critica", "socorro")
    assert triagem.sugerir("relato", "Rua molhada", None)["prioridade"] == "baixa"
    assert triagem.sugerir("alagamento", "tem uma gestante", None)["prioridade"] == "alta"


def test_sos_nunca_e_fechado_sem_atendimento(api, como):
    o = _ocorrencia(api, como)
    for situacao in ("encerrada", "atendida"):
        assert _mudar(api, como, o, situacao=situacao, motivo="parece trote").status_code == 409
    # Mudar o tipo não serve de atalho: o tipo original continua valendo.
    r = _mudar(api, como, o, tipo="relato", motivo="engano")
    assert r.status_code == 200
    assert _mudar(api, como, r.json(), situacao="encerrada", motivo="x").status_code == 409


def test_fluxo_de_atendimento_guarda_o_original_e_o_historico(api, como):
    o = _ocorrencia(api, como, tipo="relato", descricao="Rua cheia de água")
    r = _mudar(api, como, o, tipo="alagamento", prioridade="alta")
    assert r.status_code == 200, r.text
    o = r.json()
    assert (o["tipo_original"], o["tipo"], o["descricao"], o["triagem_revisada"]) == ("relato", "alagamento", "Rua cheia de água", True)
    o = _mudar(api, como, o, situacao="em_atendimento").json()
    assert o["responsavel_nome"] == "Agente de revisão (demo)"
    assert _mudar(api, como, o, situacao="atendida").status_code == 409  # sem motivo
    o = _mudar(api, como, o, situacao="atendida", motivo="Equipe foi ao local").json()
    assert o["encerrada_em"] and o["desfecho"] == "Equipe foi ao local"
    h = api.get(f"/auditoria?entidade=ocorrencia&entidade_id={o['id']}", headers=como("consulta")).json()
    assert [e["acao"] for e in h] == ["ocorrencia_mudou"] * 3 + ["ocorrencia_recebida"]
    assert "90000" not in str(h)


def test_duas_pessoas_mudando_ao_mesmo_tempo(api, como):
    o = _ocorrencia(api, como)
    assert _mudar(api, como, o, situacao="em_atendimento").status_code == 200
    assert _mudar(api, como, o, prioridade="baixa", motivo="x").status_code == 409


def test_repetidas_sao_so_sugeridas(api, como):
    a = _ocorrencia(api, como)
    b = _ocorrencia(api, como, chave_cliente="aparelho-0987654321", lat=-31.7700)
    assert b["proximas"] == [a["id"]] and b["situacao"] == "recebida"
    assert _mudar(api, como, b, duplicada_de_id=b["id"], motivo="x").status_code == 409
    r = _mudar(api, como, b, duplicada_de_id=a["id"], motivo="Mesma casa, conferido por telefone")
    assert (r.json()["situacao"], r.json()["duplicada_de_id"]) == ("encerrada", a["id"])


def test_consulta_nao_ve_contato_nem_muda(api, como):
    o = _ocorrencia(api, como)
    vista = api.get("/ocorrencias", headers=como("consulta")).json()[0]
    assert o["contato"] == SOS["contato"] and "oculto" in vista["contato"]
    assert api.patch(f"/ocorrencias/{o['id']}", json={"versao": 1}, headers=como("consulta")).status_code == 403


# ---- Abrigos, estoque e transportes


def test_ocupacao_nunca_passa_da_capacidade(api, como, abrigo):
    caminho, h = f"/abrigos/{abrigo['id']}/ocupacao", como("revisao")
    with ThreadPoolExecutor(5) as p:
        codigos = list(p.map(lambda _: api.post(caminho, json={"variacao": 3, "motivo": "chegada"}, headers=h).status_code, range(5)))
    assert sorted(codigos) == [200, 200, 200, 409, 409]
    assert api.post(caminho, json={"variacao": -10, "motivo": "saída"}, headers=h).status_code == 409
    assert api.put(f"/abrigos/{abrigo['id']}", json={**ABRIGO, "capacidade": 5}, headers=h).status_code == 409
    assert api.put(f"/abrigos/{abrigo['id']}", json={**ABRIGO, "situacao": "fechado"}, headers=h).status_code == 409
    publico = api.get("/publico/abrigos").json()[0]
    assert publico["vagas"] == 1 and not {"contato", "observacoes", "ocupacao"} & publico.keys()


def test_abrigo_fechado_nao_aparece_no_app_nem_recebe_gente(api, como):
    a = api.post("/abrigos", json={**ABRIGO, "situacao": "preparando"}, headers=como("revisao")).json()
    assert api.get("/publico/abrigos").json() == []
    r = api.post(f"/abrigos/{a['id']}/ocupacao", json={"variacao": 1, "motivo": "chegada"}, headers=como("revisao"))
    assert r.status_code == 409


def test_exposicao_do_abrigo_as_manchas(api, como, banco):
    """Um ponto dentro da mancha D é apontado; sem coordenadas, a exposição é desconhecida."""
    from sqlalchemy import select

    from app.config.sqlite_geo import _geom
    from app.models.mare import Mancha, previsoes_manchas
    from app.models.previsao import Previsao

    with banco() as db:
        g = db.scalars(select(Mancha.geom).join(previsoes_manchas).join(Previsao).where(
            Previsao.cenario == "D", Previsao.horizonte_horas == 24)).first()
        ponto = _geom(g.data).representative_point()
    r = api.post("/abrigos", json={**ABRIGO, "lat": ponto.y, "lon": ponto.x}, headers=como("revisao")).json()
    assert any(e["cenario"] == "D" and e["horizonte_horas"] == 24 for e in r["exposicao"])
    sem = api.post("/abrigos", json={**ABRIGO, "nome": "Sem ponto", "lat": None, "lon": None}, headers=como("revisao")).json()
    assert sem["exposicao"] is None


def test_estoque_nao_fica_negativo_e_os_movimentos_fecham(api, como, abrigo):
    h = como("revisao")
    outro = api.post("/abrigos", json={**ABRIGO, "nome": "Outro"}, headers=h).json()
    item = api.post("/estoque", json={"abrigo_id": abrigo["id"], "nome": "Água", "unidade": "L", "minimo": 5}, headers=h).json()
    mover = lambda **m: api.post(f"/estoque/{item['id']}/movimentos", json=m, headers=h)  # noqa: E731
    assert mover(tipo="saida", quantidade=1).status_code == 409
    assert mover(tipo="doacao", quantidade=10.5).json()["saldo"] == 10.5
    assert mover(tipo="transferencia", quantidade=4, destino_abrigo_id=outro["id"]).json()["saldo"] == 6.5
    assert mover(tipo="transferencia", quantidade=4).status_code == 409
    assert mover(tipo="saida", quantidade=7).status_code == 409
    assert mover(tipo="doacao", quantidade=-3).status_code == 422
    itens = {i["abrigo_id"]: i for i in api.get("/estoque", headers=h).json()}
    assert (itens[abrigo["id"]]["quantidade"], itens[outro["id"]]["quantidade"]) == (6.5, 4)
    movimentos = api.get("/estoque/movimentos", headers=h).json()
    for i in itens.values():
        assert sum(m["quantidade"] for m in movimentos if m["item_id"] == i["id"]) == i["quantidade"]


def test_atribuicoes_de_transporte(api, como, abrigo):
    h = como("revisao")
    pedir = lambda **m: api.post("/transportes", json={"origem": "Rua A", "abrigo_id": abrigo["id"], "pessoas": 4, **m}, headers=h)  # noqa: E731
    mudar = lambda t, **m: api.patch(f"/transportes/{t['id']}", json=m, headers=h)  # noqa: E731
    motorista = api.post("/voluntarios", json={"nome": "Motorista", "dirige": True}, headers=h).json()
    sem_carro = api.post("/voluntarios", json={"nome": "Cozinha"}, headers=h).json()
    assert pedir(precisa_acessivel=True).status_code == 409 and pedir(com_animais=True).status_code == 409
    a, b = pedir().json(), pedir().json()
    assert pedir(pessoas=3).status_code == 409  # 8 a caminho de 10 vagas
    assert mudar(a, situacao="concluido").status_code == 409
    assert mudar(a, situacao="designado", voluntario_id=sem_carro["id"]).status_code == 409
    assert mudar(a, situacao="designado", voluntario_id=motorista["id"]).status_code == 200
    assert mudar(b, situacao="designado", voluntario_id=motorista["id"]).status_code == 409  # já está em outro
    assert mudar(a, situacao="em_rota").status_code == 200 and mudar(a, situacao="concluido").status_code == 200
    assert mudar(a, situacao="concluido").status_code == 409  # não soma duas vezes
    assert api.get("/abrigos", headers=h).json()[0]["ocupacao"] == 4
    assert mudar(b, situacao="designado", voluntario_id=motorista["id"]).status_code == 200


# ---- Sistema


def test_agentes_e_configuracoes_sao_da_administracao(api, como):
    novo = {"usuario": "maria", "nome": "Maria", "perfil": "revisao", "senha": "senha-de-teste"}
    assert api.post("/agentes", json=novo, headers=como("publicacao")).status_code == 403
    r = api.post("/agentes", json=novo, headers=como("admin"))
    assert r.status_code == 201 and "senha" not in r.text
    assert api.post("/agentes", json=novo, headers=como("admin")).status_code == 409
    token = api.post("/sessao", json={"usuario": "maria", "senha": "senha-de-teste"}).json()["token"]
    api.patch(f"/agentes/{r.json()['id']}", json={"ativo": False}, headers=como("admin"))
    assert api.get("/sessao", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    eu = api.get("/sessao", headers=como("admin")).json()["id"]
    assert api.patch(f"/agentes/{eu}", json={"perfil": "consulta"}, headers=como("admin")).status_code == 409
    assert "senha-de-teste" not in api.get("/auditoria", headers=como("admin")).text


def test_configuracao_tem_limites_e_fica_no_historico(api, como):
    assert api.put("/configuracoes/rodada_antiga_h", json={"valor": 0}, headers=como("admin")).status_code == 422
    assert api.put("/configuracoes/rodada_antiga_h", json={"valor": 12}, headers=como("revisao")).status_code == 403
    r = api.put("/configuracoes/rodada_antiga_h", json={"valor": 12}, headers=como("admin")).json()
    assert next(c for c in r if c["chave"] == "rodada_antiga_h")["valor"] == 12
    e = api.get("/auditoria?entidade=configuracao", headers=como("consulta")).json()[0]
    assert e["detalhes"] == {"de": 24, "para": 12}


def test_dados_ficticios_sao_marcados_e_criados_uma_vez(banco, api, como):
    from scripts import demo_operacoes

    with banco() as db:
        assert demo_operacoes.criar(db) and not demo_operacoes.criar(db)
    assert all(a["ficticio"] for a in api.get("/publico/abrigos").json())
    r = api.get("/operacoes/resumo", headers=como("consulta")).json()
    assert (r["sos_abertos"], r["sos_sem_responsavel"], r["vagas"]) == (3, 3, 82)


def test_limpeza_apaga_so_o_contato_de_ocorrencia_encerrada_antiga(banco, api, como, monkeypatch):
    from scripts import limpar_banco

    antiga, aberta = _ocorrencia(api, como), _ocorrencia(api, como, chave_cliente="aparelho-0987654321")
    with banco() as db:
        o = db.get(Ocorrencia, antiga["id"])
        o.situacao, o.encerrada_em = "atendida", AGORA - timedelta(days=40)
        db.commit()
    monkeypatch.setattr(limpar_banco, "SessionLocal", banco)
    limpar_banco.limpar(30, dry_run=True)
    with banco() as db:
        assert db.get(Ocorrencia, antiga["id"]).contato
    limpar_banco.limpar(30, dry_run=False)
    with banco() as db:
        o = db.get(Ocorrencia, antiga["id"])
        assert o.contato is None and o.descricao == SOS["descricao"] and db.get(Ocorrencia, aberta["id"]).contato
