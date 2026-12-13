"""rodar_mare sem rodar modelo nem banco: escolha do modelo, comandos do v2 e pasta importada."""

import subprocess

import pytest

from scripts import importar_motor, rodar_mare


def test_padrao_e_v2_na_regua_do_porto():
    a = rodar_mare.parse_args(["--regua", "2.35"])
    assert a.modelo == "v2" and a.referencia == "porto"


def test_comandos_v2_levam_nivel_regua_e_fonte():
    prever, exportar = rodar_mare.comandos_v2(3.03, "eclusa", "simulação", "py")
    assert prever == ["py", "src/prever.py", "--nivel", "3.030", "--regua", "eclusa", "--fonte", "simulação"]
    assert exportar == ["py", "src/exportar_app.py"]


def test_v2_roda_os_dois_passos_e_importa_a_saida_do_v2(monkeypatch):
    chamados, importados = [], []
    monkeypatch.setattr(rodar_mare, "PASTAS_CACHE", [])
    monkeypatch.setattr(rodar_mare.subprocess, "run",
                        lambda cmd, cwd: chamados.append((cmd[1], cwd)) or subprocess.CompletedProcess(cmd, 0))
    monkeypatch.setattr(importar_motor, "importar", lambda pasta, dry_run, iniciada_em: importados.append((pasta, dry_run)))
    assert rodar_mare.main(["--regua", "2.0", "--dry-run"]) == 0
    assert chamados == [("src/prever.py", rodar_mare.PASTA_V2), ("src/exportar_app.py", rodar_mare.PASTA_V2)]
    assert importados == [(rodar_mare.SAIDA_V2, True)]


def test_v2_falhando_nao_importa(monkeypatch):
    importados = []
    monkeypatch.setattr(rodar_mare, "PASTAS_CACHE", [])
    monkeypatch.setattr(rodar_mare.subprocess, "run", lambda cmd, cwd: subprocess.CompletedProcess(cmd, 2))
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
    prever, exportar = rodar_mare.comandos_v2(None, "eclusa", None, "py")
    assert prever == ["py", "src/prever.py"]
    assert exportar == ["py", "src/exportar_app.py"]


def test_telemetria_roda_o_v2_sem_nivel_e_importa(monkeypatch):
    chamados, importados = [], []
    monkeypatch.setattr(rodar_mare, "PASTAS_CACHE", [])
    monkeypatch.setattr(rodar_mare.subprocess, "run",
                        lambda cmd, cwd: chamados.append(cmd[1:]) or subprocess.CompletedProcess(cmd, 0))
    monkeypatch.setattr(importar_motor, "importar", lambda pasta, dry_run, iniciada_em: importados.append(pasta))
    monkeypatch.setattr(rodar_mare, "regua_mais_recente", lambda: pytest.fail("não devia ler o banco"))
    assert rodar_mare.main(["--telemetria", "--dry-run"]) == 0
    assert chamados == [["src/prever.py"], ["src/exportar_app.py"]]
    assert importados == [rodar_mare.SAIDA_V2]


def test_telemetria_falhando_usa_a_leitura_do_banco(monkeypatch):
    chamados = []

    def run(cmd, cwd):
        chamados.append(cmd[1:])
        sem_nivel = cmd[1] == "src/prever.py" and "--nivel" not in cmd
        return subprocess.CompletedProcess(cmd, 1 if sem_nivel else 0)

    monkeypatch.setattr(rodar_mare, "PASTAS_CACHE", [])
    monkeypatch.setattr(rodar_mare.subprocess, "run", run)
    monkeypatch.setattr(rodar_mare, "regua_mais_recente", lambda: (2.4, "Defesa Civil"))
    monkeypatch.setattr(importar_motor, "importar", lambda *a, **k: None)
    assert rodar_mare.main(["--telemetria", "--dry-run"]) == 0
    assert chamados[0] == ["src/prever.py"]
    assert chamados[1][:3] == ["src/prever.py", "--nivel", "2.400"]


def test_telemetria_sem_banco_para_com_erro(monkeypatch):
    monkeypatch.setattr(rodar_mare, "PASTAS_CACHE", [])
    monkeypatch.setattr(rodar_mare.subprocess, "run", lambda cmd, cwd: subprocess.CompletedProcess(cmd, 1))
    monkeypatch.setattr(rodar_mare, "regua_mais_recente", lambda: None)
    assert rodar_mare.main(["--telemetria", "--dry-run"]) == 1


@pytest.mark.parametrize("args", [["--telemetria", "--regua", "2.0"], ["--telemetria", "--modelo", "v1"]])
def test_telemetria_combinacoes_invalidas(args):
    assert rodar_mare.main(args) == 1
