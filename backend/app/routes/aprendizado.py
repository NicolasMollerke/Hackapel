"""Aprendizado do modelo, execuções em segundo plano e o aviso de novidades da central."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.agente import Agente, EventoAuditoria
from app.models.execucao import ExecucaoModelo, StatusExecucao
from app.repositories.mare_repositories import da_versao_exibida
from app.schemas import aprendizado as s
from app.services import acesso, aprendizado, tarefas

router = APIRouter(tags=["aprendizado"], dependencies=[Depends(acesso.consulta)])


@router.get("/aprendizado")
def ver():
    return aprendizado.painel()


@router.post("/aprendizado/{acao}")
def trocar_versao(
    acao: str, entrada: s.TrocaEntrada, db: Session = Depends(get_db), eu: Agente = Depends(acesso.administracao)
):
    """`promover` ou `reverter`. Sempre decisão de uma pessoa, com motivo; as regras do v2 podem recusar."""
    if acao not in ("promover", "reverter"):
        raise HTTPException(404, "Ação não encontrada")
    if not tarefas.ligado():
        raise HTTPException(503, "Este servidor não guarda as versões do modelo")
    antes = (aprendizado.painel()["operacao"] or {}).get("ativo")
    aprendizado.trocar(acao, eu.nome, entrada.motivo.strip())
    depois = aprendizado.painel()
    acesso.auditar(db, eu, f"modelo_{acao}", "aprendizado", (depois["operacao"] or {}).get("ativo"), de=antes,
                   motivo=entrada.motivo.strip())
    db.commit()
    return depois


@router.get("/tarefas/atual", response_model=s.EstadoTarefas)
def tarefa_atual(db: Session = Depends(get_db)):
    """Com o tempo esperado de cada execução: o da última que terminou neste servidor."""
    return {"ligado": tarefas.ligado(), "tarefa": tarefas.atual(db),
            "estimativas_s": {t: tarefas.estimativa_s(db, t) for t in tarefas.ESTIMATIVA_S}}


@router.post("/tarefas", response_model=s.TarefaSaida, status_code=202)
def pedir_tarefa(entrada: s.TarefaEntrada, db: Session = Depends(get_db), eu: Agente = Depends(acesso.publicacao)):
    if entrada.tipo == "candidato":
        eu = acesso.exigir(acesso.Perfil.administracao)(eu)
    return tarefas.iniciar(db, entrada.tipo, eu)


@router.post("/tarefas/{tarefa_id}/cancelar", response_model=s.TarefaSaida, status_code=202)
def cancelar_treino(tarefa_id: int, db: Session = Depends(get_db), eu: Agente = Depends(acesso.administracao)):
    return tarefas.cancelar(db, tarefa_id, eu)


@router.get("/central/novidades", response_model=s.Novidades)
def novidades(db: Session = Depends(get_db)):
    ultima = db.execute(select(ExecucaoModelo.id, ExecucaoModelo.iniciada_em)
                        .where(ExecucaoModelo.status == StatusExecucao.sucesso, da_versao_exibida())
                        .order_by(ExecucaoModelo.iniciada_em.desc(), ExecucaoModelo.id.desc()).limit(1)).first()
    return {"execucao_id": ultima.id if ultima else None, "execucao_em": ultima.iniciada_em if ultima else None,
            "evento_id": db.scalar(select(func.max(EventoAuditoria.id))) or 0, "tarefa": tarefas.atual(db)}
