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
