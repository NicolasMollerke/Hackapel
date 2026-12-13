"""Separa as falhas da rodada por etapa, para quem chama (backend/scripts/rodar_mare.py) saber o que fazer.

Cada etapa sai com um código próprio. Só "aquisicao" (régua fora do ar, vazia ou velha) justifica tentar outra
leitura; nas outras, trocar a régua esconderia o problema. A mensagem vai para o arquivo de MARE_ERRO, se houver.
"""
import os
import sys
import traceback
from contextlib import contextmanager

CODIGOS = dict(aquisicao=10, meteorologia=11, inferencia=12, exportacao=13)


@contextmanager
def etapa(nome):
    try:
        yield
    except SystemExit as erro:
        if erro.code in CODIGOS.values():
            raise
        falhar(nome, str(erro.code))
    except Exception as erro:
        traceback.print_exc()
        falhar(nome, f"{type(erro).__name__}: {erro}")


def falhar(nome, mensagem):
    print(f"[{nome}] {mensagem}", file=sys.stderr)
    if os.environ.get("MARE_ERRO"):
        with open(os.environ["MARE_ERRO"], "w", encoding="utf-8") as f:
            f.write(mensagem[:2000])
    raise SystemExit(CODIGOS[nome])
