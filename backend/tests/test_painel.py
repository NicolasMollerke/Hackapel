"""GET /painel/resumo, /tempo/previsao, /regua/historico e /previsoes/atual."""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

import dados
from app.models.execucao import StatusExecucao
from app.models.previsao import StatusPrevisao
from app.repositories import leituras_repositories, mare_repositories
from app.services import painel as servico


@pytest.fixture
def banco(monkeypatch):
    """Execução com sucesso + previsões + leitura, servidos pelos repositórios trocados."""
    estado = {
        "ultima": dados.execucao(),
        "sucesso": dados.execucao(),
        "painel": dados.painel(),
        "previsoes": dados.previsoes(),
        "leitura": dados.leitura(),
    }
    monkeypatch.setattr(mare_repositories, "ultima_execucao",
                        lambda db, so_sucesso=False: estado["sucesso"] if so_sucesso else estado["ultima"])
    monkeypatch.setattr(mare_repositories, "painel", lambda db, i: estado["painel"])
    monkeypatch.setattr(mare_repositories, "previsoes_da_execucao", lambda db, i: estado["previsoes"])
    monkeypatch.setattr(leituras_repositories, "ultima", lambda db, e: estado["leitura"])
    return estado


def test_resumo_sem_execucao_404(client, banco):
    banco["ultima"] = banco["sucesso"] = None
    r = client.get("/painel/resumo")
    assert r.status_code == 404
    assert r.json()["detail"] == "Nenhuma execução do modelo ainda"


def test_resumo_completo(client, banco):
    banco["previsoes"][3].status = StatusPrevisao.aprovada
    r = client.get("/painel/resumo")
    assert r.status_code == 200
    j = r.json()
    assert j["regua"] == {"valor_m": "2.35", "medido_em": "2026-12-12T21:58:00Z",
                          "fonte": "Defesa Civil", "origem": "leitura"}
    assert j["versao_modelo"] == "MARÉ modelo 1.2"
    assert j["domicilios_hoje"] == {"resiste": 1725, "falha": 1725}
    assert j["referencia_2024"] == {"regua_m": 3.12, "domicilios": 10680}
    assert j["pendentes"] == 7
    assert j["execucao"]["status"] == "sucesso"
    assert j["saturacao"]["chuva_60d_mm"] == 154.0 and j["saturacao"]["erro"] is None
    assert [h["horizonte_dias"] for h in j["horizontes"]] == [0, 1, 2, 3]
    h3 = j["horizontes"][3]
    assert (h3["nivel_min_m"], h3["nivel_central_m"], h3["nivel_max_m"]) == (1.78, 2.0, 2.23)
    assert h3["domicilios_faixa"] == {"resiste": {"min": 3, "max": 2785}, "falha": {"min": 3, "max": 2820}}
    assert j["horizontes"][1]["previsoes"]["falha"] == {"id": 13, "status": "aprovada"}
    assert j["aviso_dique"]["ativo"] is False


def test_resumo_regua_da_execucao_sem_leitura(client, banco):
    banco["leitura"] = None
    j = client.get("/painel/resumo").json()
    assert j["regua"]["origem"] == "execucao" and j["regua"]["valor_m"] == "2.00"


def test_resumo_mostra_ultima_execucao_com_erro(client, banco):
    banco["ultima"] = dados.execucao(id=2, status=StatusExecucao.erro)
    j = client.get("/painel/resumo").json()
    assert j["execucao"]["id"] == 2 and j["execucao"]["status"] == "erro"
    assert j["dados_execucao_id"] == 1


def test_resumo_saturacao_com_erro(client, banco):
    banco["painel"] = dados.painel(saturacao_chuva={"erro": "sem dados de chuva"})
    assert client.get("/painel/resumo").json()["saturacao"]["erro"] == "sem dados de chuva"


def test_aviso_dique_criterio():
    def h(d, r, f):
        return {"horizonte_dias": d, "domicilios_central": {"resiste": r, "falha": f}}

    assert servico.aviso_dique([h(0, 3200, 3554)], {})["ativo"] is False  # +11%
    aviso = servico.aviso_dique([h(0, 3200, 3554), h(2, 3200, 14000)], {})
    assert aviso["ativo"] is True and aviso["horizonte_dias"] == 2
    assert servico.aviso_dique([h(0, 10, 100)], {})["ativo"] is False  # razão alta, diferença pequena
    nota = {"enchente": {"aviso_sem_dique": {"texto": "pessimista", "nivel_informado_acima": True}}}
    assert servico.aviso_dique([h(0, 1, 1)], nota)["nota_modelo"] == "pessimista"


def test_tempo_previsao(client, banco):
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    banco["painel"] = dados.painel(hoje=hoje - timedelta(days=1))  # gerado ontem: 6 dias a partir de hoje
    r = client.get("/tempo/previsao?dias=7")
    assert r.status_code == 200
    dias = r.json()
    assert dias[0]["dia"] == hoje.isoformat() and len(dias) == 6
    assert dias[0] == {"dia": hoje.isoformat(), "chuva_mm": 2.0, "chuva_max_1h_mm": None, "rajada_kmh": 42.0,
                       "temp_max_c": 25.4, "temp_min_c": 19.6, "prob_trovoada": 0.07, "pior_nivel": "verde"}
    assert (dias[1]["prob_trovoada"], dias[1]["pior_nivel"]) == (0.8, "laranja")
    assert len(client.get("/tempo/previsao?dias=2").json()) == 2
    assert client.get("/tempo/previsao?dias=8").status_code == 422


def test_tempo_previsao_sem_execucao(client, banco):
    banco["sucesso"] = None
    assert client.get("/tempo/previsao").status_code == 404


def test_regua_historico(client, monkeypatch):
    chamado = {}

    def historico(db, estacao, desde):
        chamado["desde"] = desde
        return [dados.leitura("2.10"), dados.leitura("2.35")]

    monkeypatch.setattr(leituras_repositories, "historico", historico)
    r = client.get("/regua/historico?dias=30")
    assert r.status_code == 200 and [l["nivel_m"] for l in r.json()] == ["2.10", "2.35"]
    esperado = datetime.now(timezone.utc) - timedelta(days=30)
    assert abs((chamado["desde"] - esperado).total_seconds()) < 60
    assert client.get("/regua/historico?dias=0").status_code == 422


def test_previsao_atual(client, db, monkeypatch):
    previsoes = dados.previsoes()
    previsoes[2].status = StatusPrevisao.aprovada  # h1 resiste
    db.guardar(dados.execucao())
    monkeypatch.setattr(mare_repositories, "execucao_atual_mare", lambda db: 1)
    monkeypatch.setattr(mare_repositories, "previsoes_da_execucao", lambda db, i: previsoes)

    j = client.get("/previsoes/atual").json()  # padrão: resiste, hoje
    assert j["previsao"]["id"] == 10 and j["validada"] is False
    assert j["domicilios"] == {"resiste": 1725, "falha": 1800}
    assert j["execucao"]["versao_modelo"] == "MARÉ modelo 1.2"
    assert {c["cenario_dique"] for c in j["cenarios"]} == {"resiste", "falha"}

    j = client.get("/previsoes/atual?horizonte_dias=1").json()
    assert j["previsao"]["id"] == 12 and j["validada"] is True
    assert client.get("/previsoes/atual?cenario_dique=falha&horizonte_dias=3").json()["previsao"]["id"] == 17
    assert client.get("/previsoes/atual?horizonte_dias=4").status_code == 422


def test_previsao_atual_sem_mare(client, monkeypatch):
    monkeypatch.setattr(mare_repositories, "execucao_atual_mare", lambda db: None)
    assert client.get("/previsoes/atual").status_code == 404


def test_execucao_atual_prefere_validada():
    """A consulta procura primeiro uma execução com previsão aprovada ou ajustada."""
    from sqlalchemy.dialects import postgresql

    consultas = []

    class Sessao:
        def scalars(self, consulta):
            consultas.append(str(consulta.compile(dialect=postgresql.dialect(),
                                                  compile_kwargs={"literal_binds": True})))
            return type("R", (), {"first": lambda s: None if len(consultas) == 1 else 5})()

    assert mare_repositories.execucao_atual_mare(Sessao()) == 5
    assert "status IN ('aprovada', 'ajustada')" in consultas[0]
    assert "status IN" not in consultas[1] and "origem = 'modelo_mare'" in consultas[1]


def test_dias_de_tempo_ignora_dias_fora_da_janela():
    p = dados.painel(hoje=date(2026, 12, 12))
    assert [d["dia"] for d in servico.dias_de_tempo(p, date(2026, 12, 17), 7)] == [
        date(2026, 12, 17), date(2026, 12, 18)]


def test_so_a_versao_exibida():
    """Painel, app e situação usam só as execuções da versão exibida (v2 por padrão)."""
    from sqlalchemy.dialects import postgresql

    from app.models.previsao import StatusPrevisao as S
    from app.repositories import previsoes_repositories

    consultas = []

    class Sessao:
        def scalars(self, consulta):
            consultas.append(str(consulta.compile(dialect=postgresql.dialect(),
                                                  compile_kwargs={"literal_binds": True})))
            return type("R", (), {"first": lambda s: None})()

    assert mare_repositories.VERSAO_EXIBIDA == "MARÉ v2"
    mare_repositories.ultima_execucao(Sessao(), so_sucesso=True)
    mare_repositories.execucao_atual_mare(Sessao())
    previsoes_repositories.ultima(Sessao(), S.aprovada)
    assert len(consultas) == 4
    for c in consultas:
        assert "versao_modelo LIKE 'MARÉ v2' ||" in c, c
