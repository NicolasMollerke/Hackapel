"""Acesso, rodada completa do v2, ajuste recalculado, publicação, retirada e régua (banco real)."""

import json
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, text, update

from app.services import motor

PUBLICAR = {"justificativa": "Liberado na reunião das 22h.", "validade_horas": 12, "confirmar": True}


@pytest.fixture
def v2_disponivel():
    """O cálculo sob demanda usa o ambiente do ML/v2, que nem toda máquina tem."""
    import os

    if not os.path.exists(motor.python_v2()) or "ML/v2" not in motor.python_v2():
        pytest.skip("ambiente do ML/v2 não instalado")


@pytest.fixture
def motor_falso(monkeypatch):
    """Resultados prontos, para testar o fluxo sem rodar o modelo."""
    def executar(pedidos):
        return [{
            "chave": f"{p['cenario']}-{p['nivel']}-{p['chuva_mm']}".ljust(64, "0"),
            "parametros": {"nivel_mm": round(p["nivel"] * 1000), "cenario": p["cenario"], "chuva_mm": p["chuva_mm"],
                           "bombas": p["bombas"] or 1, "regua": p["regua"]},
            "domicilios": round(p["nivel"] * 1000), "infraestrutura": [],
            "microrregioes": [{"codigo": "1.1", "nome": "X", "macrorregiao": "Y", "domicilios": p["nivel"] * 100}],
            "mancha": [{"profundidade": "ate 0,5 m", "area_km2": p["nivel"],
                        "geometry": {"type": "Polygon", "coordinates": [[[-52.3, -31.8], [-52.29, -31.8],
                                                                        [-52.29, -31.79], [-52.3, -31.8]]]}}],
        } for p in pedidos]

    monkeypatch.setattr(motor, "_executar", executar)


def aprovar(api, como, pid):
    r = api.post(f"/previsoes/{pid}/revisao", json={"decisao": "aprovar", "justificativa": "Conferido"},
                 headers=como("revisao"))
    assert r.status_code == 201, r.text


def publicar(api, como, pid, **troca):
    return api.post("/publicacoes", json={**PUBLICAR, "previsao_id": pid, **troca}, headers=como("publicacao"))


# --- acesso


@pytest.mark.parametrize("rota", ["/rodadas", "/rodadas/1", "/painel/resumo", "/previsoes",
                                  "/central/alertas", "/publicacoes", "/execucoes/ultima", "/execucoes/1/painel"])
def test_rotas_internas_exigem_sessao(api, como, rota):
    assert api.get(rota).status_code == 401
    assert api.get(rota, headers={"Authorization": "Bearer inventado"}).status_code == 401
    assert api.get(rota, headers=como("consulta")).status_code == 200


def test_perfis(api, como, previsao):
    pid = previsao(0, "A")
    corpo = {"decisao": "aprovar", "justificativa": "Conferido"}
    assert api.post(f"/previsoes/{pid}/revisao", json=corpo).status_code == 401
    assert api.post(f"/previsoes/{pid}/revisao", json=corpo, headers=como("consulta")).status_code == 403
    aprovar(api, como, pid)
    r = api.post("/publicacoes", json={**PUBLICAR, "previsao_id": pid}, headers=como("revisao"))
    assert r.status_code == 403


def test_senha_errada_e_limite(api):
    for _ in range(5):
        assert api.post("/sessao", json={"usuario": "admin", "senha": "x"}).status_code == 401
    assert api.post("/sessao", json={"usuario": "admin", "senha": "demo"}).status_code == 429


def test_sair_encerra_a_sessao(api, como):
    h = como("consulta")
    assert api.get("/sessao", headers=h).json()["perfil"] == "consulta"
    assert api.delete("/sessao", headers=h).status_code == 204
    assert api.get("/rodadas", headers=h).status_code == 401


def test_token_nao_fica_no_banco(api, como, banco):
    token = como("admin")["Authorization"].split()[1]
    with banco() as s:
        assert token not in str(s.execute(text("SELECT * FROM sessoes_agente")).all())


# --- rodada completa


def test_nove_horizontes_e_sete_cenarios(api, como):
    r = api.get("/rodadas/1", headers=como("consulta")).json()
    assert [h["horizonte_horas"] for h in r["horizontes"]] == [0, 1, 3, 6, 12, 24, 48, 72, 168]
    for h in r["horizontes"]:
        assert sorted(h["cenarios"]) == list("ABCDEFG")
        assert h["nivel"]["p05"] <= h["nivel"]["p50"] <= h["nivel"]["p95"] and h["alvo_em"]
        g = h["cenarios"]["G"]
        assert g["domicilios"]["p50"] is None and g["esperado"] is None
    assert r["execucao"]["referencia"] == "eclusa" and r["execucao"]["regua_medida_em"]
    assert r["cota_atencao_m"] and r["limites"] and r["do_v1"]
    # 1, 3, 6 e 12 h não viram "hoje".
    curtas = api.get("/previsoes?horizonte_dias=0", headers=como("consulta")).json()
    assert {p["horizonte_horas"] for p in curtas} == {0}


def test_niveis_vizinhos_nao_dividem_mancha(banco):
    """Regressão: 1,02/1,03 m e 1,04/1,05 m caíam na mesma chave. Confere a geometria, não só a contagem."""
    from app.models.mare import Mancha

    with banco() as s:
        d = s.scalars(select(Mancha).where(Mancha.cenario == "D", Mancha.acao == "atencao")).all()
        por_nivel = {m.nivel_regua_m: bytes(m.geom.data) for m in d}
        chaves = {m.chave for m in d}
    assert len(por_nivel) == len(set(por_nivel.values())) == len(chaves) == 8
    assert {1.021, 1.028, 1.04, 1.045} <= {float(n) for n in por_nivel}


def test_detalhes_da_previsao(api, como, previsao):
    j = api.get(f"/previsoes/{previsao(72, 'F')}/detalhes", headers=como("consulta")).json()
    assert j["tipo_impacto"] == "distribuicao" and j["microrregioes"][0]["id"]
    doms = [m["domicilios"] for m in j["microrregioes"]]
    assert doms == sorted(doms, reverse=True) and doms[0] > 0


def test_reimportar_nao_duplica(banco):
    from app.models.leitura import LeituraNivel
    from app.models.mare import Mancha
    from scripts import importar_motor
    from scripts.preparar_demo import SAIDA_V2

    conta = lambda s, m: len(s.scalars(select(m.id)).all())
    with banco() as s:
        antes = conta(s, Mancha), conta(s, LeituraNivel)
        importar_motor.gravar(s, importar_motor.montar(importar_motor.ler_saida(SAIDA_V2)),
                              datetime.now(timezone.utc))
        s.commit()
        assert (conta(s, Mancha), conta(s, LeituraNivel)) == antes


def test_arquivos_de_rodadas_diferentes_sao_recusados():
    from scripts import importar_motor
    from scripts.preparar_demo import SAIDA_V2

    dados = importar_motor.ler_saida(SAIDA_V2)
    dados["previsoes_v2"] = {**dados["previsoes_v2"], "gerado_em": "2026-12-11T08:00:00-03:00"}
    with pytest.raises(importar_motor.ErroImportacao, match="rodadas diferentes"):
        importar_motor.montar(dados)


# --- publicação


def test_publicar_exige_aprovacao_da_propria_previsao(api, como, previsao):
    d48, a0 = previsao(48, "D"), previsao(0, "A")
    assert publicar(api, como, d48).status_code == 409
    aprovar(api, como, d48)
    r = publicar(api, como, a0)  # aprovar D em 48 h não libera A em 0 h
    assert r.status_code == 409 and "não libera esta" in r.json()["detail"]
    assert publicar(api, como, d48, confirmar=False).status_code == 422
    assert publicar(api, como, d48).status_code == 201
    mapa = api.get("/publico/mapa").json()
    assert mapa["estado"] == "vigente" and mapa["publicacao"]["previsao_id"] == d48
    assert (mapa["publicacao"]["cenario"], mapa["publicacao"]["horizonte_horas"]) == ("D", 48)
    assert mapa["areas"]["features"] and "justificativa" not in json.dumps(mapa)
    # Mapa, situação e a rota do app antigo contam a mesma história.
    canal = api.get("/situacao").json()["canal"]
    assert canal["horizonte_horas"] == 48 and canal["publicacao_id"] == mapa["publicacao"]["id"]
    assert api.get("/previsoes/atual?cenario_dique=falha&horizonte_dias=2").json()["validada"] is True
    assert api.get("/previsoes/atual").status_code == 404
    assert api.get(f"/previsoes/{d48}/areas").status_code == 200
    assert api.get(f"/previsoes/{a0}/areas").status_code == 404
    assert publicar(api, como, d48).status_code == 409  # publicação duplicada


def test_substituir_e_retirar(api, como, previsao):
    a, d = previsao(24, "A"), previsao(24, "D")
    aprovar(api, como, a), aprovar(api, como, d)
    publicar(api, como, a), publicar(api, como, d)
    h = como("consulta")
    assert [p["estado"] for p in api.get("/publicacoes", headers=h).json()] == ["publicada", "substituida"]
    aviso = api.post("/alertas", headers=como("revisao"), json={
        "titulo": "Atenção", "mensagem": "Acompanhe.", "acao": "atencao", "microrregiao_ids": [1], "previsao_id": d}).json()
    api.post(f"/alertas/{aviso['id']}/publicar", json={"confirmar": True}, headers=como("publicacao"))
    pid = api.get("/publico/mapa").json()["publicacao"]["id"]
    r = api.post(f"/publicacoes/{pid}/retirar", json={"motivo": "Nível baixou", "encerrar_avisos": True},
                 headers=como("publicacao"))
    assert r.status_code == 200 and r.json()["estado"] == "retirada"
    mapa = api.get("/publico/mapa").json()
    assert (mapa["estado"], mapa["motivo"], mapa["areas"]) == ("sem_publicacao", "retirada", None)
    assert api.get("/alertas?em_vigor=true").json() == [] and api.get("/situacao").json()["canal"]["publicacao_id"] is None
    assert api.post(f"/publicacoes/{pid}/retirar", json={"motivo": "De novo"}, headers=como("publicacao")).status_code == 409


def test_publicacao_expira(api, como, previsao, banco):
    from app.models.publicacao import Publicacao

    pid = previsao(24, "A")
    aprovar(api, como, pid), publicar(api, como, pid)
    with banco() as s:
        s.execute(update(Publicacao).values(valida_ate=datetime.now(timezone.utc) - timedelta(minutes=1)))
        s.commit()
    assert api.get("/publico/mapa").json()["motivo"] == "expirada"
    assert api.get("/situacao").json()["canal"]["nivel_previsto_m"] is None
    assert publicar(api, como, pid).status_code == 201  # renovar a mesma previsão é permitido


def test_previsao_antiga_pede_confirmacao(api, como, previsao, banco):
    from app.models.previsao import Previsao

    pid = previsao(0, "D")
    with banco() as s:
        s.execute(update(Previsao).values(alvo_em=datetime.now(timezone.utc) - timedelta(days=3)))
        s.commit()
    aprovar(api, como, pid)
    assert publicar(api, como, pid).status_code == 409
    assert publicar(api, como, pid, aceitar_antiga=True).status_code == 201


# --- ajuste


def test_ajuste_cria_derivada_recalculada(api, como, previsao, motor_falso):
    pid, h = previsao(24, "D"), como("revisao")
    ajuste = {"nivel_ajustado_m": 1.5, "cenario": "B"}
    previa = api.post(f"/previsoes/{pid}/ajuste/previa", json=ajuste, headers=h).json()
    assert previa["diferencas"]["domicilios"] == {"antes": 1021, "depois": 1500, "absoluta": 479, "percentual": 46.9}
    assert api.get(f"/previsoes/{pid}", headers=h).json()["status"] == "pendente"  # prévia não decide nada

    r = api.post(f"/previsoes/{pid}/revisao", headers=h,
                 json={"decisao": "ajustar", "justificativa": "Régua do Porto mais alta", **ajuste})
    assert r.status_code == 201, r.text
    nova = r.json()["previsao_derivada_id"]
    d = api.get(f"/previsoes/{nova}", headers=h).json()
    assert d["previsao_origem_id"] == pid and d["tipo_impacto"] == "condicional" and d["status"] == "aprovada"
    assert (float(d["nivel_canal_m"]), d["cenario"], d["domicilios_atingidos"]) == (1.5, "B", 1500)
    assert d["nivel_min_m"] is None and d["domicilios_p05"] is None  # nível fixo não tem faixa
    original = api.get(f"/previsoes/{pid}", headers=h).json()
    assert original["status"] == "ajustada" and float(original["nivel_canal_m"]) == 1.021
    assert publicar(api, como, pid).status_code == 409  # a original ajustada não se publica
    assert publicar(api, como, nova).status_code == 201
    assert api.get("/publico/mapa").json()["publicacao"]["cenario"] == "B"
    cen = next(x for x in api.get("/rodadas/1", headers=h).json()["horizontes"] if x["horizonte_horas"] == 24)
    assert cen["cenarios"]["D"]["derivada_id"] == nova and cen["cenarios"]["B"]["previsao_id"] != nova


def test_ajuste_com_motor_fora_nao_decide(api, como, previsao, monkeypatch):
    monkeypatch.setattr(motor, "_executar", lambda p: (_ for _ in ()).throw(motor.MotorIndisponivel("sem ambiente")))
    pid, h = previsao(24, "D"), como("revisao")
    r = api.post(f"/previsoes/{pid}/revisao", headers=h,
                 json={"decisao": "ajustar", "justificativa": "Teste", "nivel_ajustado_m": 1.5})
    assert r.status_code == 503
    assert api.get(f"/previsoes/{pid}", headers=h).json()["status"] == "pendente"


def test_simulacao_com_o_motor_de_verdade(api, como, banco, v2_disponivel):
    from app.models.previsao import Previsao

    corpo = {"nivel_m": 3.12, "referencia": "porto", "cenario_a": "B", "cenario_b": "D"}
    r = api.post("/simulacoes", json=corpo, headers=como("consulta"))
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["simulacao"] is True and j["b"]["domicilios"] > j["a"]["domicilios"] > 0
    dif = j["diferencas"]
    assert dif["domicilios"]["absoluta"] == j["b"]["domicilios"] - j["a"]["domicilios"]
    assert dif["microrregioes"] and j["b"]["areas"]["features"]
    assert api.post("/simulacoes", json={**corpo, "cenario_b": "G"}, headers=como("consulta")).status_code == 422
    with banco() as s:
        assert len(s.scalars(select(Previsao.id)).all()) == 63  # não virou previsão


def test_diferenca_sem_base_nao_tem_percentual():
    assert motor._diferenca(0, 12) == {"antes": 0, "depois": 12, "absoluta": 12, "percentual": None}


# --- régua e falhas


def test_regua_so_compara_a_mesma_referencia(api, como):
    h = como("revisao")
    assert api.post("/regua", json={"nivel_m": 1.5, "fonte": "Vistoria"}, headers=h).status_code == 422  # sem régua
    futuro = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()
    base = {"nivel_m": 1.9, "referencia": "porto", "fonte": "Vistoria"}
    assert api.post("/regua", json={**base, "medido_em": futuro}, headers=h).status_code == 422
    assert api.post("/regua", json=base).status_code == 401
    assert api.post("/regua", json=base, headers=h).status_code == 201
    regua = api.get("/painel/resumo", headers=h).json()["regua"]
    assert regua["referencia"] == "eclusa" and float(regua["valor_m"]) == 1.04  # a do Porto não entra
    assert api.post("/regua", json={**base, "referencia": "eclusa", "nivel_m": 1.11}, headers=h).status_code == 201
    j = api.get("/painel/resumo", headers=h).json()
    assert float(j["regua"]["valor_m"]) == 1.11 and float(j["regua_previsao"]["valor_m"]) == 1.04
    assert len(api.get("/regua/historico?dias=365&referencia=porto").json()) == 1
    assert len(api.get("/regua/historico?dias=365&referencia=eclusa").json()) > 1000


def test_ultima_tentativa_com_erro(api, como, banco, monkeypatch):
    from app.config import database
    from scripts import rodar_mare

    monkeypatch.setattr(database, "SessionLocal", banco)
    rodar_mare.registrar_erro(rodar_mare.VERSOES["v2"], datetime.now(timezone.utc), "aquisicao", "ANA fora do ar",
                              fonte=rodar_mare.FONTE_ANA)
    h = como("consulta")
    j = api.get("/painel/resumo", headers=h).json()
    assert j["execucao"]["status"] == "erro" and j["execucao"]["etapa_erro"] == "aquisicao"
    assert j["dados_execucao_id"] == 1  # os números continuam sendo os da rodada anterior
    ultima = api.get("/rodadas", headers=h).json()[0]
    assert ultima["regua_m"] is None and ultima["fonte_regua"] == rodar_mare.FONTE_ANA


def test_troca_de_versao(api, como, monkeypatch):
    from app.repositories import mare_repositories

    monkeypatch.setattr(mare_repositories, "VERSAO_EXIBIDA", "MARÉ modelo 1")
    h = como("consulta")
    assert api.get("/painel/resumo", headers=h).status_code == 404
    assert api.get("/rodadas", headers=h).json() == []
    assert len(api.get("/rodadas?todas_versoes=true", headers=h).json()) == 1  # histórico preservado
