"""Leitura do aprendizado do MARÉ v2. As contas são do aprender.py (resultados/aprendizado.json); aqui só se lê.

Validação retroativa (o que o modelo teria previsto, refeito depois), validação histórica (testes do desenvolvimento) e
operação (previsões gravadas antes do evento e medidas depois) são coisas diferentes e saem separadas. A retroativa vem
de um arquivo versionado: aparece também no servidor publicado, onde o modelo não roda.
"""

import csv
import json
import sqlite3
import subprocess
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from app.services import motor
from app.services.tarefas import OCUPADO

RECUSADO = 20
FUSO = timezone(timedelta(hours=-3))  # o livro do v2 grava horários de Brasília, alguns sem fuso
PREVISAO_ARQUIVADA = "previsão arquivada"


def _caminho(nome: str):
    return motor.PASTA_V2 / nome


def _json(nome: str) -> dict | None:
    try:
        return json.loads(_caminho(nome).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _hora(texto: str | None) -> str | None:
    if not texto:
        return None
    d = datetime.fromisoformat(texto)
    return (d if d.tzinfo else d.replace(tzinfo=FUSO)).isoformat()


def _numero(texto: str) -> float | None:
    return round(float(texto), 3) if texto else None


def historico() -> list[dict]:
    """Testes com eventos fora do treino: um bloco por evento e recorte, v2 ao lado da persistência."""
    blocos: dict[str, dict] = {}
    try:
        with _caminho("resultados/metricas_modelos.csv").open(encoding="utf-8") as arquivo:
            for linha in csv.DictReader(arquivo):
                partes = [p.strip() for p in linha["teste"].split("|")]
                if linha["modulo"] != "A nível horário" or len(partes) != 3 or partes[2] != PREVISAO_ARQUIVADA:
                    continue
                bloco = blocos.setdefault(linha["teste"], {"evento": partes[0], "nivel_alto": partes[1] != "tudo",
                                                          "recorte": partes[1], "prazos": {}})
                prazo = bloco["prazos"].setdefault(int(float(linha["horizonte_h"])), {})
                prazo["horas"] = int(float(linha["horizonte_h"]))
                if linha["modelo"] == "v2":
                    prazo |= {"n": int(float(linha["n"])), "erro_cm": _numero(linha["MAE_cm"]),
                              "vies_cm": _numero(linha["vies_cm"]), "erro_pico_cm": _numero(linha["erro_pico_cm"]),
                              "cobertura": _numero(linha["cobertura90"])}
                elif linha["modelo"] == "persistencia":
                    prazo["persistencia_cm"] = _numero(linha["MAE_cm"])
    except OSError:
        return []
    return [{**b, "prazos": [b["prazos"][h] for h in sorted(b["prazos"])]} for b in blocos.values()]


def registros() -> dict:
    """Decisões e execuções do livro do v2, que é só de acréscimo. Aberto só para leitura."""
    livro = _caminho("dados_processados/mare_v2.sqlite3")
    if not livro.exists():
        return {"livro": False, "decisoes": [], "execucoes": []}
    try:
        db = sqlite3.connect(f"{livro.as_uri()}?mode=ro", uri=True, timeout=5)
        try:
            decisoes = db.execute("SELECT instante, acao, de, para, por, motivo FROM decisao ORDER BY instante DESC LIMIT 50").fetchall()
            execucoes = db.execute("SELECT instante, status, mensagem FROM execucao ORDER BY instante DESC LIMIT 10").fetchall()
        finally:
            db.close()
    except sqlite3.Error:
        return {"livro": False, "decisoes": [], "execucoes": []}
    return {"livro": True,
            "decisoes": [dict(zip(("quando", "acao", "de", "para", "por", "motivo"), d)) for d in decisoes],
            "execucoes": [{"quando": q, "status": s, "avisos": json.loads(m or "[]")} for q, s, m in execucoes]}


def painel() -> dict:
    op = _json("resultados/aprendizado.json")
    if op and (obs := op.get("observacoes")):
        op["observacoes"] = {**obs, **{k: _hora(obs.get(k)) for k in ("de", "ate", "proximo_alvo")}}
    for m in ((op or {}).get("modelos") or {}).values():
        if m:
            m["treinado_ate"] = _hora(m["treinado_ate"])
    return {"operacao": op, "retroativa": _json("resultados/retroativa.json"), "historico": historico(),
            "confianca": (_json("config/horizontes.json") or {}).get("horizontes", {}), **registros()}


def trocar(acao: str, por: str, motivo: str) -> None:
    """Promover ou reverter. As regras são do aprender.py; a recusa volta com o motivo."""
    # Com "=", um motivo começado por "--" não vira outra opção.
    try:
        r = subprocess.run([motor.python_v2(), "src/aprender.py", acao, f"--por={por}", f"--motivo={motivo}"],
                           cwd=motor.PASTA_V2, text=True, capture_output=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as erro:
        raise motor.MotorIndisponivel(f"a troca não terminou ({type(erro).__name__})") from erro
    ultima = (r.stderr.strip().splitlines() or ["sem mensagem"])[-1][:500]
    if r.returncode in (RECUSADO, OCUPADO):
        raise HTTPException(409, ultima)
    if r.returncode != 0:
        raise motor.MotorIndisponivel(ultima)
