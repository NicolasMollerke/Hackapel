"""P3: tarefas em segundo plano (uma por vez, nova tentativa só onde adianta), novidades e troca de versão."""

import json
import sys
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest

from app.models.execucao import ExecucaoModelo, StatusExecucao
from app.models.tarefa import TarefaModelo
from app.services import aprendizado, motor, tarefas

PY = sys.executable


@pytest.fixture(autouse=True)
def demo(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "1")
    monkeypatch.setattr(tarefas, "ESPERAS_S", {"aquisicao": (0, 0), "meteorologia": (0, 0), "importacao": (0,)})
    monkeypatch.setattr(tarefas, "SINAL_S", 0.05)


def _passo(codigo: str, tmp_path, obrigatorio=True, limite_s=20) -> tarefas.Passo:
    return tarefas.Passo("teste", [PY, "-c", codigo], tmp_path, limite_s, obrigatorio)


def _fim(api, como, limite=15):
    ate = time.monotonic() + limite
    while time.monotonic() < ate:
        t = api.get("/tarefas/atual", headers=como("consulta")).json()["tarefa"]
        if t["situacao"] != "em_andamento":
            return t
        time.sleep(0.05)
    raise AssertionError("a tarefa não terminou")


def _pedir(api, como, perfil="admin", tipo="rodada"):
    return api.post("/tarefas", json={"tipo": tipo}, headers=como(perfil))


def test_roda_em_segundo_plano_e_so_uma_por_vez(api, como, monkeypatch, tmp_path):
    solta = tmp_path / "solta"
    codigo = f"import time, pathlib\nwhile not pathlib.Path({str(solta)!r}).exists(): time.sleep(.02)\nprint('ok')"
    monkeypatch.setattr(tarefas, "passos", lambda tipo: [_passo(codigo, tmp_path)])
    r = _pedir(api, como)
    assert r.status_code == 202 and r.json()["situacao"] == "em_andamento"
    assert _pedir(api, como).status_code == 409
    assert api.get("/central/novidades", headers=como("consulta")).json()["tarefa"]["situacao"] == "em_andamento"
    solta.touch()
    assert _fim(api, como)["situacao"] == "concluida"
    assert _pedir(api, como).status_code == 202  # a trava foi solta
    _fim(api, como)


def test_pedidos_simultaneos_criam_uma_tarefa(api, como, monkeypatch, tmp_path, banco):
    monkeypatch.setattr(tarefas, "passos", lambda tipo: [_passo("import time; time.sleep(1)", tmp_path)])
    como("admin")
    codigos = []
    fios = [threading.Thread(target=lambda: codigos.append(_pedir(api, como).status_code)) for _ in range(4)]
    [f.start() for f in fios]
    [f.join() for f in fios]
    assert sorted(codigos) == [202, 409, 409, 409]
    _fim(api, como)
    with banco() as db:
        assert db.query(TarefaModelo).count() == 1


@pytest.mark.parametrize("etapa,vezes", [("aquisicao", 3), ("meteorologia", 3), ("inferencia", 1), ("exportacao", 1)])
def test_so_repete_a_etapa_que_pode_se_resolver(api, como, banco, monkeypatch, tmp_path, etapa, vezes):
    chamadas = []

    def rodar(passo, sinal):
        chamadas.append(passo.comando)
        with banco() as db:
            agora = datetime.now(timezone.utc)
            db.add(ExecucaoModelo(iniciada_em=agora, finalizada_em=agora, versao_modelo="MARÉ v2.0 (experimental)",
                                  etapa_erro=etapa, status=StatusExecucao.erro, mensagem="fora do ar"))
            db.commit()
        return 1, "x"

    monkeypatch.setattr(tarefas, "_rodar", rodar)
    _pedir(api, como)
    t = _fim(api, como)
    assert (t["situacao"], len(chamadas)) == ("falhou", vezes) and t["mensagem"] == f"{etapa}: fora do ar"
    # A última rodada com sucesso continua sendo a do painel.
    assert api.get("/central/novidades", headers=como("consulta")).json()["execucao_id"] == 1


def test_importacao_repete_so_a_importacao(api, como, banco, monkeypatch):
    chamadas = []

    def rodar(passo, sinal):
        chamadas.append(" ".join(passo.comando))
        if len(chamadas) > 1:
            return 0, "ok"
        with banco() as db:
            agora = datetime.now(timezone.utc)
            db.add(ExecucaoModelo(iniciada_em=agora, finalizada_em=agora, etapa_erro="importacao",
                                  versao_modelo="MARÉ v2.0 (experimental)", status=StatusExecucao.erro, mensagem="banco"))
            db.commit()
        return 1, "x"

    monkeypatch.setattr(tarefas, "_rodar", rodar)
    _pedir(api, como)
    assert _fim(api, como)["situacao"] == "concluida"
    assert "rodar_mare" in chamadas[0] and "importar_motor" in chamadas[1] and "aprender.py" in chamadas[2]
    assert len(chamadas) == 3


def test_falha_no_aprendizado_nao_desfaz_a_rodada(api, como, monkeypatch, tmp_path):
    monkeypatch.setattr(tarefas, "passos", lambda tipo: [
        _passo("print('ok')", tmp_path), _passo("raise SystemExit('sem rede')", tmp_path, obrigatorio=False)])
    _pedir(api, como)
    t = _fim(api, como)
    assert t["situacao"] == "concluida" and "sem rede" in t["mensagem"]


def test_passou_do_limite(api, como, monkeypatch, tmp_path):
    monkeypatch.setattr(tarefas, "passos", lambda tipo: [_passo("import time; time.sleep(30)", tmp_path, limite_s=0)])
    _pedir(api, como)
    assert "limite" in _fim(api, como)["mensagem"]


def test_servidor_que_caiu_nao_prende_a_trava(api, como, banco, monkeypatch, tmp_path):
    antes = datetime.now(timezone.utc) - timedelta(minutes=10)
    with banco() as db:
        db.add(TarefaModelo(tipo="rodada", situacao="em_andamento", trava="modelo", passos=2, descricao="x",
                            pedida_por="x", iniciada_em=antes, atualizada_em=antes))
        db.commit()
    assert api.get("/tarefas/atual", headers=como("consulta")).json()["tarefa"]["situacao"] == "interrompida"
    monkeypatch.setattr(tarefas, "passos", lambda tipo: [_passo("pass", tmp_path)])
    assert _pedir(api, como).status_code == 202
    _fim(api, como)


def test_quem_pode_e_onde(api, como, monkeypatch):
    assert _pedir(api, como, "revisao").status_code == 403
    assert _pedir(api, como, "publicacao", "candidato").status_code == 403
    assert api.get("/aprendizado").status_code == 401
    corpo = {"motivo": "teste da regra"}
    assert api.post("/aprendizado/promover", json=corpo, headers=como("publicacao")).status_code == 403
    monkeypatch.delenv("MODO_DEMO")
    assert _pedir(api, como).status_code == 503
    assert api.post("/aprendizado/promover", json=corpo, headers=como("admin")).status_code == 503


def test_painel_separa_historico_de_operacao(api, como):
    d = api.get("/aprendizado", headers=como("consulta")).json()
    assert {b["evento"].split(" (")[0] for b in d["historico"]} == {"Porto 2024", "Eclusa jul-dez/2026"}
    assert len(d["historico"]) == 4 and all(len(b["prazos"]) == 8 for b in d["historico"])
    p = d["historico"][0]["prazos"][0]
    assert p["erro_cm"] and p["persistencia_cm"] and "pares" not in p
    assert d["operacao"]["regua"] == "eclusa" and d["operacao"]["ativo"]


def test_retroativa_sai_separada_da_operacao(api, como, monkeypatch):
    """Vale também no servidor publicado, que não roda o modelo: o resultado já vem gravado."""
    monkeypatch.delenv("MODO_DEMO")
    monkeypatch.setattr(tarefas, "ligado", lambda: False)
    d = aprendizado.painel()
    assert d["retroativa"]["origem"] == "retroativa" and {p["id"] for p in d["retroativa"]["periodos"]} == {"tudo", "2024", "2026"}
    assert "retroativa" not in d["operacao"] and all(p["ativo"]["erro_cm"] for p in d["retroativa"]["periodos"][0]["prazos"])


@pytest.fixture
def falso_v2(tmp_path, monkeypatch):
    """Um aprender.py de mentira: a troca de verdade é testada em ML/v2/testes."""
    for pasta in ("src", "resultados", "config"):
        (tmp_path / pasta).mkdir()
    (tmp_path / "resultados/aprendizado.json").write_text(json.dumps({"ativo": "velho"}))
    (tmp_path / "src/aprender.py").write_text(
        "import sys, json, pathlib\n"
        "if 'recuse' in sys.argv[3]: print('Promoção recusada: 3 de 60 dias de comparação.', file=sys.stderr); sys.exit(20)\n"
        "pathlib.Path('argumentos').write_text(json.dumps(sys.argv[1:]))\n"
        "pathlib.Path('resultados/aprendizado.json').write_text(json.dumps({'ativo': 'novo'}))\n")
    monkeypatch.setattr(motor, "PASTA_V2", tmp_path)
    monkeypatch.setattr(motor, "python_v2", lambda: PY)
    return tmp_path


def test_troca_auditada_e_recusa_com_motivo(api, como, falso_v2):
    r = api.post("/aprendizado/promover", json={"motivo": "recuse"}, headers=como("admin"))
    assert r.status_code == 409 and "3 de 60 dias" in r.json()["detail"]
    r = api.post("/aprendizado/promover", json={"motivo": "--nota melhor em cheia"}, headers=como("admin"))
    assert r.status_code == 200 and r.json()["operacao"]["ativo"] == "novo"
    assert json.loads((falso_v2 / "argumentos").read_text())[2] == "--motivo=--nota melhor em cheia"
    eventos = api.get("/auditoria?entidade=aprendizado", headers=como("consulta")).json()
    assert [(e["acao"], e["entidade_id"], e["detalhes"]["de"]) for e in eventos] == [("modelo_promover", "novo", "velho")]


def test_sem_arquivos_do_v2_a_tela_continua(api, como, falso_v2):
    (falso_v2 / "resultados/aprendizado.json").unlink()
    d = api.get("/aprendizado", headers=como("consulta")).json()
    assert d["operacao"] is None and d["historico"] == [] and d["livro"] is False


def test_livro_so_para_leitura(falso_v2):
    import sqlite3

    (falso_v2 / "dados_processados").mkdir()
    with sqlite3.connect(falso_v2 / "dados_processados/mare_v2.sqlite3") as db:
        db.execute("CREATE TABLE decisao(instante, acao, de, para, por, motivo, metricas)")
        db.execute("CREATE TABLE execucao(instante, status, mensagem)")
        db.execute("INSERT INTO decisao VALUES('2026-12-13T00:00:00-03:00','promover','a','b','Fulano','x','{}')")
    assert aprendizado.registros()["decisoes"][0]["para"] == "b"


def test_novidades_mudam_com_evento_novo(api, como):
    antes = api.get("/central/novidades", headers=como("consulta")).json()
    api.put("/configuracoes/atualizacao_s", json={"valor": 30}, headers=como("admin"))
    depois = api.get("/central/novidades", headers=como("consulta")).json()
    assert depois["evento_id"] > antes["evento_id"] and depois["execucao_id"] == antes["execucao_id"] == 1
