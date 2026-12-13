"""Execuções pesadas em segundo plano, uma por vez, com progresso e nova tentativa só onde adianta.

Não é um agendador: a rodada de todo dia continua no workflow "MARÉ diário". Aqui ficam as pedidas pela
central, com os mesmos comandos do workflow, em outro processo.
"""

import os
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.models.agente import Agente
from app.models.execucao import ExecucaoModelo, StatusExecucao
from app.models.tarefa import TarefaModelo
from app.services import acesso, motor

RAIZ = Path(__file__).resolve().parents[2]
SAIDA_V2 = motor.PASTA_V2 / "resultados" / "app"
OCUPADO = 75  # aprender.py e rodar_mare.py: outra execução em curso neste computador
SINAL_S = 10
SEM_SINAL = timedelta(minutes=3)

# Só a etapa que pode se resolver sozinha ganha outra chance, e com espera. Erro de conta ou de exportação
# daria o mesmo resultado; na importação, repete só a importação.
ESPERAS_S = {"aquisicao": (30, 120), "meteorologia": (30, 120), "importacao": (5,)}


@dataclass
class Passo:
    descricao: str
    comando: list[str]
    pasta: Path
    limite_s: int
    obrigatorio: bool = True


def _aprender(acao: str, descricao: str, limite_s: int, obrigatorio: bool = True) -> Passo:
    return Passo(descricao, [motor.python_v2(), "src/aprender.py", acao], motor.PASTA_V2, limite_s, obrigatorio)


def passos(tipo: str) -> list[Passo]:
    registrar = "Registrando previsões e medições para o aprendizado"
    if tipo == "rodada":
        return [Passo("Rodando o modelo com a telemetria da ANA e a previsão do tempo",
                      [sys.executable, "-m", "scripts.rodar_mare", "--telemetria"], RAIZ, 20 * 60),
                _aprender("diario", registrar, 10 * 60, obrigatorio=False)]
    if tipo == "aprendizado":
        return [_aprender("diario", registrar, 10 * 60)]
    return [_aprender("candidato", "Baixando dados novos e treinando um candidato", 3 * 3600)]


def ligado() -> bool:
    """Fora da demonstração fica desligado, a não ser que o servidor tenha o ambiente do modelo e diga isso."""
    return (acesso.modo_demo() or os.getenv("RODAR_MODELO") == "1") and (motor.PASTA_V2 / "src").exists()


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def atual(db: Session) -> TarefaModelo | None:
    """A mais recente. Uma tarefa sem sinal há minutos morreu com o servidor: solta a trava."""
    t = db.scalars(select(TarefaModelo).order_by(TarefaModelo.id.desc()).limit(1)).first()
    if t and t.situacao == "em_andamento" and t.atualizada_em < _agora() - SEM_SINAL:
        t.situacao, t.trava, t.finalizada_em = "interrompida", None, _agora()
        t.mensagem = "O servidor parou no meio da execução. Peça de novo."
        db.commit()
    return t


def iniciar(db: Session, tipo: str, agente: Agente) -> TarefaModelo:
    if not ligado():
        raise HTTPException(503, "Este servidor não roda o modelo. A rodada vem do agendamento diário")
    atual(db)
    plano = passos(tipo)
    t = TarefaModelo(tipo=tipo, situacao="em_andamento", trava="modelo", passos=len(plano),
                     descricao=plano[0].descricao, pedida_por=agente.nome, iniciada_em=_agora(), atualizada_em=_agora())
    db.add(t)
    try:
        db.flush()
    except IntegrityError as erro:
        db.rollback()
        raise HTTPException(409, "Já há uma execução em andamento. Espere ela terminar") from erro
    acesso.auditar(db, agente, "tarefa_pedida", "aprendizado", t.id, tipo=tipo)
    db.commit()
    threading.Thread(target=_executar, args=(sessionmaker(db.get_bind()), t.id, plano), daemon=True).start()
    return t


def _gravar(sessoes, tarefa_id: int, tolerar: bool = False, **campos) -> None:
    for tentativa in range(5):
        try:
            with sessoes() as db:
                t = db.get(TarefaModelo, tarefa_id)
                for campo, valor in {"atualizada_em": _agora(), **campos}.items():
                    setattr(t, campo, valor)
                db.commit()
                return
        except OperationalError:  # a rodada está gravando no mesmo SQLite
            if tolerar:
                return
            time.sleep(1 + tentativa)
    raise RuntimeError("não consegui gravar o andamento da tarefa")


def _rodar(passo: Passo, sinal) -> tuple[int, str]:
    """Roda o comando avisando que está vivo. Devolve o código e a última linha escrita."""
    fim = time.monotonic() + passo.limite_s
    processo = subprocess.Popen(passo.comando, cwd=passo.pasta, text=True, errors="replace",
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    linhas: list[str] = []
    leitor = threading.Thread(target=lambda: linhas.extend(li.strip() for li in processo.stdout if li.strip()), daemon=True)
    leitor.start()
    while True:
        try:
            codigo = processo.wait(SINAL_S)
            break
        except subprocess.TimeoutExpired:
            if time.monotonic() > fim:
                processo.kill()
                processo.wait()
                return -1, f"passou do limite de {passo.limite_s // 60} minutos"
            sinal()
    leitor.join(5)
    return codigo, (linhas[-1] if linhas else "sem mensagem")[:500]


def _etapa_da_falha(sessoes, desde: datetime) -> tuple[str | None, str | None]:
    """A rodada que falha se registra sozinha, com a etapa."""
    with sessoes() as db:
        e = db.scalars(select(ExecucaoModelo).where(
            ExecucaoModelo.status == StatusExecucao.erro, ExecucaoModelo.iniciada_em >= desde,
        ).order_by(ExecucaoModelo.id.desc()).limit(1)).first()
        return (e.etapa_erro, e.mensagem) if e else (None, None)


def _esperar(segundos: float, sinal) -> None:
    fim = time.monotonic() + segundos
    while (falta := fim - time.monotonic()) > 0:
        time.sleep(min(falta, SINAL_S))
        sinal()


def _executar_passo(sessoes, tarefa_id: int, tipo: str, passo: Passo, sinal) -> str | None:
    """None se deu certo; senão, o motivo."""
    tentativa, comando = 1, passo
    while True:
        desde = _agora()
        codigo, ultima = _rodar(comando, sinal)
        if codigo == 0:
            return None
        if codigo == OCUPADO:
            return "Outra execução do modelo já está em curso neste computador."
        etapa, motivo = _etapa_da_falha(sessoes, desde) if "scripts.rodar_mare" in comando.comando else (None, None)
        if comando is not passo:
            etapa = "importacao"
        esperas = ESPERAS_S.get(etapa, ())
        motivo = f"{etapa}: {motivo or ultima}" if etapa else ultima
        if tentativa > len(esperas):
            return motivo
        espera = esperas[tentativa - 1]
        tentativa += 1
        if etapa == "importacao":
            comando = Passo("Importando de novo", [sys.executable, "-m", "scripts.importar_motor", "--saida", str(SAIDA_V2)],
                            RAIZ, 5 * 60)
        _gravar(sessoes, tarefa_id, tentativa=tentativa, mensagem=f"Falhou em {motivo[:300]}. Nova tentativa em {espera} s.")
        _esperar(espera, sinal)


def _executar(sessoes, tarefa_id: int, plano: list[Passo]) -> None:
    sinal = lambda: _gravar(sessoes, tarefa_id, tolerar=True)  # noqa: E731
    situacao, avisos = "concluida", []
    try:
        with sessoes() as db:
            tipo = db.get(TarefaModelo, tarefa_id).tipo
        for n, passo in enumerate(plano, start=1):
            _gravar(sessoes, tarefa_id, passo=n, descricao=passo.descricao, tentativa=1, mensagem=None)
            motivo = _executar_passo(sessoes, tarefa_id, tipo, passo, sinal)
            if motivo and passo.obrigatorio:
                situacao, avisos = "falhou", [motivo]
                break
            if motivo:
                avisos.append(f"A rodada entrou, mas faltou uma parte ({passo.descricao.lower()}): {motivo}")
    except Exception as erro:  # nunca deixa a trava presa
        situacao, avisos = "falhou", [f"{type(erro).__name__}: {erro}"]
    mensagem = " ".join(avisos)[:2000] or None
    _gravar(sessoes, tarefa_id, situacao=situacao, trava=None, finalizada_em=_agora(), mensagem=mensagem)
    with sessoes() as db:
        acesso.auditar(db, None, f"tarefa_{situacao}", "aprendizado", tarefa_id, **({"motivo": mensagem} if mensagem else {}))
        db.commit()
