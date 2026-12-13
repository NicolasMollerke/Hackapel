"""Execuções pesadas em segundo plano, uma por vez, com progresso e nova tentativa só onde adianta.

Não é um agendador: a rodada de todo dia continua no workflow "MARÉ diário". Aqui ficam as pedidas pela
central, com os mesmos comandos do workflow, em outro processo.
"""

import atexit
import os
import signal
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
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
    resultado: str | None = None  # o que o comando disse na linha RESULTADO, para mostrar no fim


class Cancelada(Exception):
    pass


@dataclass
class Sinal:
    """Avisa que a tarefa está viva, conta em que etapa ela está e carrega o pedido de cancelamento."""

    sessoes: sessionmaker
    tarefa_id: int
    cancelada: threading.Event = field(default_factory=threading.Event)
    por: str = ""
    processo: subprocess.Popen | None = None

    def __call__(self, **campos) -> None:
        _gravar(self.sessoes, self.tarefa_id, tolerar=True, **campos)

    def linha(self, texto: str) -> None:
        """O treino escreve "ETAPA 2/5 descrição"."""
        if m := re.match(r"ETAPA (\d+)/(\d+) (.+)", texto):
            self(passo=int(m[1]), passos=int(m[2]), descricao=m[3][:200])

    def encerrar(self, espera_s: float = 10) -> None:
        """Pede para o comando parar, com os processos que ele abriu; se não parar, encerra à força."""
        p = self.processo
        if p is None or p.poll() is not None:
            return
        _matar(p, signal.SIGTERM)
        try:
            p.wait(espera_s)
        except subprocess.TimeoutExpired:
            _matar(p, getattr(signal, "SIGKILL", signal.SIGTERM))


def _matar(p: subprocess.Popen, sinal: int) -> None:
    try:
        os.killpg(p.pid, sinal) if hasattr(os, "killpg") else p.terminate()
    except (ProcessLookupError, PermissionError):
        pass


_em_curso: dict[int, Sinal] = {}


@atexit.register
def _encerrar_todas() -> None:
    """O treino tem grupo de processos próprio: sem isto, continuaria rodando depois do servidor."""
    for s in list(_em_curso.values()):
        s.encerrar(3)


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
    return [_aprender("candidato", "Preparando o treino", 3 * 3600)]


def ligado() -> bool:
    """Fora da demonstração fica desligado, a não ser que o servidor tenha o ambiente do modelo e diga isso."""
    return (acesso.modo_demo() or os.getenv("RODAR_MODELO") == "1") and (motor.PASTA_V2 / "src").exists()


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def falta_para_treinar() -> str | None:
    """Os dados ou pacotes que faltam neste computador. Pergunta ao v2 sem carregar o modelo."""
    try:
        r = subprocess.run([motor.python_v2(), "src/dados_treino.py"], cwd=motor.PASTA_V2, text=True,
                           capture_output=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return "O Python do modelo não abriu neste computador."
    return r.stdout.strip() or (f"Não consegui conferir os dados: {(r.stderr.strip() or 'erro').splitlines()[-1][:200]}" if r.returncode else None)


ETAPAS_DO_TREINO = 5  # as que o aprender.py anuncia
# Antes da primeira vez neste servidor; depois vale o tempo da última que terminou.
ESTIMATIVA_S = {"rodada": 4 * 60, "aprendizado": 60, "candidato": 15 * 60}


def estimativa_s(db: Session, tipo: str) -> int:
    t = db.scalars(select(TarefaModelo).where(TarefaModelo.tipo == tipo, TarefaModelo.situacao == "concluida",
                                              TarefaModelo.finalizada_em.is_not(None))
                   .order_by(TarefaModelo.id.desc()).limit(1)).first()
    return max(10, round((t.finalizada_em - t.iniciada_em).total_seconds())) if t else ESTIMATIVA_S.get(tipo, 300)


def cancelar(db: Session, tarefa_id: int, agente: Agente) -> TarefaModelo:
    """Só o treino: parar uma rodada no meio da importação não ajudaria ninguém."""
    t = db.get(TarefaModelo, tarefa_id)
    if t is None:
        raise HTTPException(404, "Execução não encontrada")
    if t.tipo != "candidato":
        raise HTTPException(409, "Só o treino pode ser cancelado")
    sinal = _em_curso.get(tarefa_id)
    if t.situacao != "em_andamento" or sinal is None:
        raise HTTPException(409, "Este treino não está mais rodando")
    if not sinal.cancelada.is_set():
        sinal.por = agente.nome
        sinal.cancelada.set()
        acesso.auditar(db, agente, "tarefa_cancelar", "aprendizado", t.id, tipo=t.tipo)
        db.commit()
        threading.Thread(target=sinal.encerrar, daemon=True).start()
    return t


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
    if tipo == "candidato" and (falta := falta_para_treinar()):
        raise HTTPException(409, f"Ainda não dá para treinar. {falta}")
    plano = passos(tipo)
    if tipo == "candidato":
        plano[0].comando.append(f"--por={agente.nome}")
    t = TarefaModelo(tipo=tipo, situacao="em_andamento", trava="modelo", passos=ETAPAS_DO_TREINO if tipo == "candidato" else len(plano),
                     descricao=plano[0].descricao, pedida_por=agente.nome, iniciada_em=_agora(), atualizada_em=_agora())
    db.add(t)
    try:
        db.flush()
    except IntegrityError as erro:
        db.rollback()
        raise HTTPException(409, "Já há uma execução em andamento. Espere ela terminar") from erro
    acesso.auditar(db, agente, "tarefa_pedida", "aprendizado", t.id, tipo=tipo)
    db.commit()
    sinal = _em_curso[t.id] = Sinal(sessionmaker(db.get_bind()), t.id)
    threading.Thread(target=_executar, args=(sinal.sessoes, t.id, plano, sinal), daemon=True).start()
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
    processo = sinal.processo = subprocess.Popen(passo.comando, cwd=passo.pasta, text=True, errors="replace", start_new_session=True,
                                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if sinal.cancelada.is_set():  # o pedido chegou antes de o comando abrir
        sinal.encerrar()
    linhas: list[str] = []

    def ler() -> None:
        for li in processo.stdout:
            if li.strip():
                linhas.append(li.strip())
                sinal.linha(li.strip())

    leitor = threading.Thread(target=ler, daemon=True)
    leitor.start()
    while True:
        try:
            codigo = processo.wait(SINAL_S)
            break
        except subprocess.TimeoutExpired:
            if time.monotonic() > fim:
                sinal.encerrar(5)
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
        if sinal.cancelada.is_set() and codigo != 0:
            raise Cancelada
        if codigo == 0:
            if ultima.startswith("RESULTADO "):
                passo.resultado = ultima.removeprefix("RESULTADO ")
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


def _executar(sessoes, tarefa_id: int, plano: list[Passo], sinal: Sinal) -> None:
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
            elif passo.resultado:
                avisos.append(passo.resultado)
    except Cancelada:
        situacao, avisos = "cancelada", [f"Cancelado por {sinal.por}. O modelo ativo não mudou."]
    except Exception as erro:  # nunca deixa a trava presa
        situacao, avisos = "falhou", [f"{type(erro).__name__}: {erro}"]
    finally:
        _em_curso.pop(tarefa_id, None)
    mensagem = " ".join(avisos)[:2000] or None
    _gravar(sessoes, tarefa_id, situacao=situacao, trava=None, finalizada_em=_agora(), mensagem=mensagem)
    with sessoes() as db:
        acesso.auditar(db, None, f"tarefa_{situacao}", "aprendizado", tarefa_id, **({"motivo": mensagem} if mensagem else {}))
        db.commit()
