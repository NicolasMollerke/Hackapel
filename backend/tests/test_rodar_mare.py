"""rodar_mare sem rodar modelo nem banco: escolha do modelo, comandos do v2 e pasta importada."""

import subprocess
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from scripts import importar_motor, rodar_mare

MEDIDO = datetime(2026, 12, 12, 21, tzinfo=timezone.utc)


def leitura(nivel=2.4, fonte="Defesa Civil", referencia="eclusa"):
    return rodar_mare.Leitura(nivel, fonte, referencia, MEDIDO)


def _etapas(monkeypatch, rodar):
    """Troca os processos do modelo por `rodar(cmd, cwd)`, sem conferir o ambiente."""
    monkeypatch.setattr(rodar_mare, "conferir_ambiente_v2", lambda python: None)
    monkeypatch.setattr(rodar_mare, "_rodar_etapa", lambda cmd: (rodar(cmd, rodar_mare.PASTA_V2).returncode, ""))


def test_padrao_e_v2_na_regua_do_porto():
    a = rodar_mare.parse_args(["--regua", "2.35"])
    assert a.modelo == "v2" and a.referencia == "porto"


def test_comandos_v2_levam_nivel_regua_e_fonte():
    prever, exportar = rodar_mare.comandos_v2(leitura(3.03, "simulação"), "py")
    assert prever == ["py", "src/prever.py", "--nivel", "3.030", "--regua", "eclusa", "--fonte", "simulação",
                      "--medido-em", "2026-12-12T21:00:00+00:00"]
    assert exportar == ["py", "src/exportar_app.py"]


def test_v2_roda_os_dois_passos_e_importa_a_saida_do_v2(monkeypatch):
    chamados, importados = [], []
    monkeypatch.setattr(rodar_mare, "PASTAS_CACHE", [])
    _etapas(monkeypatch,
                        lambda cmd, cwd: chamados.append((cmd[1], cwd)) or subprocess.CompletedProcess(cmd, 0))
    monkeypatch.setattr(importar_motor, "importar", lambda pasta, dry_run, iniciada_em: importados.append((pasta, dry_run)))
    assert rodar_mare.main(["--regua", "2.0", "--dry-run"]) == 0
    assert chamados == [("src/prever.py", rodar_mare.PASTA_V2), ("src/exportar_app.py", rodar_mare.PASTA_V2)]
    assert importados == [(rodar_mare.SAIDA_V2, True)]


def test_v2_falhando_nao_importa(monkeypatch):
    importados = []
    monkeypatch.setattr(rodar_mare, "PASTAS_CACHE", [])
    _etapas(monkeypatch, lambda cmd, cwd: subprocess.CompletedProcess(cmd, 2))
    monkeypatch.setattr(importar_motor, "importar", lambda *a, **k: importados.append(a))
    assert rodar_mare.main(["--regua", "2.0", "--dry-run"]) == 1
    assert importados == []


def test_v1_continua_disponivel(monkeypatch):
    chamados = []
    monkeypatch.setattr(rodar_mare, "rodar_modelo", lambda regua, fonte, baixar: chamados.append((regua, baixar)))
    monkeypatch.setattr(importar_motor, "importar", lambda pasta, dry_run, iniciada_em: chamados.append(pasta))
    assert rodar_mare.main(["--modelo", "v1", "--regua", "2.0", "--sem-download", "--dry-run"]) == 0
    assert chamados == [(2.0, False), importar_motor.SAIDA_PADRAO]


def test_sem_download_no_v2_para_com_erro():
    assert rodar_mare.main(["--regua", "2.0", "--sem-download"]) == 1


@pytest.mark.parametrize("ref", ["porto", "eclusa", "laranjal"])
def test_referencias_aceitas(ref):
    assert rodar_mare.parse_args(["--referencia", ref]).referencia == ref


def test_comandos_v2_sem_regua_usam_a_telemetria():
    prever, exportar = rodar_mare.comandos_v2(None, "py")
    assert prever == ["py", "src/prever.py"]
    assert exportar == ["py", "src/exportar_app.py"]


def test_telemetria_roda_o_v2_sem_nivel_e_importa(monkeypatch):
    chamados, importados = [], []
    monkeypatch.setattr(rodar_mare, "PASTAS_CACHE", [])
    _etapas(monkeypatch,
                        lambda cmd, cwd: chamados.append(cmd[1:]) or subprocess.CompletedProcess(cmd, 0))
    monkeypatch.setattr(importar_motor, "importar", lambda pasta, dry_run, iniciada_em: importados.append(pasta))
    monkeypatch.setattr(rodar_mare, "regua_mais_recente", lambda ref=None: pytest.fail("não devia ler o banco"))
    assert rodar_mare.main(["--telemetria", "--dry-run"]) == 0
    assert chamados == [["src/prever.py"], ["src/exportar_app.py"]]
    assert importados == [rodar_mare.SAIDA_V2]


def test_telemetria_falhando_usa_a_leitura_do_banco(monkeypatch):
    chamados = []

    def run(cmd, cwd):
        chamados.append(cmd[1:])
        sem_nivel = cmd[1] == "src/prever.py" and "--nivel" not in cmd
        return subprocess.CompletedProcess(cmd, 10 if sem_nivel else 0)  # 10 = aquisição

    monkeypatch.setattr(rodar_mare, "PASTAS_CACHE", [])
    _etapas(monkeypatch, run)
    monkeypatch.setattr(rodar_mare, "regua_mais_recente", lambda ref=None: leitura())
    monkeypatch.setattr(importar_motor, "importar", lambda *a, **k: None)
    assert rodar_mare.main(["--telemetria", "--dry-run"]) == 0
    assert chamados[0] == ["src/prever.py"]
    # Usa a régua registrada na leitura, sem presumir que é a do Porto.
    assert chamados[1][:5] == ["src/prever.py", "--nivel", "2.400", "--regua", "eclusa"]


def test_telemetria_sem_banco_para_com_erro(monkeypatch):
    monkeypatch.setattr(rodar_mare, "PASTAS_CACHE", [])
    _etapas(monkeypatch, lambda cmd, cwd: subprocess.CompletedProcess(cmd, 10))
    monkeypatch.setattr(rodar_mare, "regua_mais_recente", lambda ref=None: None)
    assert rodar_mare.main(["--telemetria", "--dry-run"]) == 1


@pytest.mark.parametrize("args", [["--telemetria", "--regua", "2.0"], ["--telemetria", "--modelo", "v1"]])
def test_telemetria_combinacoes_invalidas(args):
    assert rodar_mare.main(args) == 1


@pytest.mark.parametrize("etapa, codigos", [
    ("meteorologia", (11, 0)), ("inferencia", (12, 0)), ("inferencia", (1, 0)), ("exportacao", (0, 13)),
])
def test_so_falha_de_aquisicao_troca_a_regua(monkeypatch, etapa, codigos):
    """Se a exportação (ou o clima, ou o modelo) falha, não roda de novo com outra régua."""
    chamados, registrados = [], []
    monkeypatch.setattr(rodar_mare, "PASTAS_CACHE", [])
    _etapas(monkeypatch, lambda cmd, cwd: chamados.append(cmd[1]) or
                        subprocess.CompletedProcess(cmd, codigos[cmd[1] == "src/exportar_app.py"]))
    monkeypatch.setattr(rodar_mare, "regua_mais_recente", lambda ref=None: pytest.fail("não devia ler o banco"))
    monkeypatch.setattr(rodar_mare, "registrar_erro", lambda *a: registrados.append(a))
    assert rodar_mare.main(["--telemetria"]) == 1
    assert chamados.count("src/prever.py") == 1
    versao, _, etapa_gravada, _, lida, fonte = registrados[0]
    assert versao.startswith("MARÉ v2") and etapa_gravada == etapa
    assert lida is None and fonte == rodar_mare.FONTE_ANA  # nível desconhecido, sem inventar zero


def test_importacao_que_falha_apos_telemetria_fica_registrada(monkeypatch):
    registrados = []
    monkeypatch.setattr(rodar_mare, "rodar_modelo_v2", lambda l: None)
    monkeypatch.setattr(importar_motor, "importar", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("banco fora")))
    monkeypatch.setattr(rodar_mare, "registrar_erro", lambda *a: registrados.append(a))
    assert rodar_mare.main(["--telemetria"]) == 1
    assert registrados[0][2] == "importacao" and registrados[0][4] is None


def _no_banco(**troca):
    return SimpleNamespace(**{"nivel_m": 2.4, "fonte": "Defesa Civil", "referencia": "laranjal", "qualidade": "informada",
                              "medido_em": MEDIDO, **troca})


def test_leitura_do_banco_valida():
    l = rodar_mare.validar_leitura(_no_banco(), MEDIDO + timedelta(hours=2))
    assert (l.nivel_m, l.referencia, l.medido_em) == (2.4, "laranjal", MEDIDO)


@pytest.mark.parametrize("troca, horas, trecho", [
    ({"referencia": None}, 1, "não diz em qual régua"),
    ({}, 13, "vencida"),
    ({"qualidade": "suspeita"}, 1, "suspeita"),
    ({}, -1, "futuro"),
])
def test_leitura_do_banco_recusada(troca, horas, trecho):
    with pytest.raises(rodar_mare.LeituraInvalida, match=trecho):
        rodar_mare.validar_leitura(_no_banco(**troca), MEDIDO + timedelta(hours=horas))


def test_leitura_de_outra_regua_nao_serve():
    with pytest.raises(rodar_mare.LeituraInvalida, match="régua laranjal"):
        rodar_mare.validar_leitura(_no_banco(), MEDIDO, "porto")


def test_segunda_rodada_sai_sem_rodar(monkeypatch, tmp_path):
    monkeypatch.setattr(rodar_mare, "PASTA_V2", tmp_path)
    monkeypatch.setattr(rodar_mare, "executar", lambda args: 0)
    with rodar_mare.uma_por_vez() as livre:
        assert livre
        assert rodar_mare.main(["--telemetria"]) == rodar_mare.OCUPADO
    assert rodar_mare.main(["--telemetria"]) == 0


def test_python_sem_os_pacotes_do_modelo_diz_o_motivo(monkeypatch):
    """Falha de 12/12 às 22:50: ficava gravado só "prever.py saiu com código 1"."""
    registrados = []
    monkeypatch.setattr(rodar_mare, "PASTAS_CACHE", [])
    monkeypatch.setattr(rodar_mare, "PACOTES_V2", ("json", "pacote_que_nao_existe"))
    monkeypatch.setattr(rodar_mare, "_rodar_etapa", lambda cmd: pytest.fail("não devia rodar o modelo"))
    monkeypatch.setattr(rodar_mare, "registrar_erro", lambda *a: registrados.append(a))
    assert rodar_mare.main(["--telemetria"]) == 1
    _, _, etapa, mensagem, *_ = registrados[0]
    assert etapa == "ambiente" and "pacote_que_nao_existe" in mensagem and "ML/v2/.venv" in mensagem


def test_saida_inesperada_guarda_a_ultima_linha_de_erro(tmp_path, monkeypatch):
    import sys

    monkeypatch.setattr(rodar_mare, "PASTA_V2", tmp_path)
    assert rodar_mare._rodar_etapa([sys.executable, "-c", "import sys; sys.exit('sem memória')"]) == (1, "sem memória")


def _plano_completo():
    from scripts import preparar_demo

    return importar_motor.montar(importar_motor.ler_saida(preparar_demo.SAIDA_V2))


def test_rodada_do_v2_tem_9_prazos_7_cenarios_e_regua(rodada_salva):
    from scripts.importar_v2 import conferir_completa

    plano = _plano_completo()
    conferir_completa(plano)
    assert len(plano["previsoes"]) == 63 and plano["execucao"]["referencia"] == "eclusa"


@pytest.mark.parametrize("estragar, trecho", [
    (lambda p: p["previsoes"].pop(), "faltam 1 das 63"),
    (lambda p: p["previsoes"][0].update(referencia=None), "régua"),
    (lambda p: p["execucao"].update(referencia=None), "régua"),
])
def test_rodada_incompleta_do_v2_nao_entra(rodada_salva, estragar, trecho):
    from scripts.importar_v2 import conferir_completa

    plano = _plano_completo()
    estragar(plano)
    with pytest.raises(importar_motor.ErroImportacao, match=trecho):
        conferir_completa(plano)
