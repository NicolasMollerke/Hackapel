from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.agente import Agente
from app.models.alerta import Alerta
from app.models.previsao import Previsao, StatusPrevisao
from app.repositories import alertas_repositories as repo
from app.schemas.alerta import AlertaCentral, AlertaEntrada, AlertaSaida, AreaSugerida, ConfirmarPublicacao
from app.services import acesso, limite

router = APIRouter(tags=["alertas"])


def _alerta(alerta_id: int, db: Session = Depends(get_db)) -> Alerta:
    alerta = db.get(Alerta, alerta_id)
    if alerta is None:
        raise HTTPException(status_code=404, detail="Alerta não encontrado")
    return alerta


def _gravar(funcao, *args):
    """Erros do repositório -> HTTP."""
    try:
        return funcao(*args)
    except repo.MicrorregioesInexistentes as erro:
        ids = ", ".join(str(i) for i in erro.ids)
        raise HTTPException(status_code=422, detail=f"Microrregiões inexistentes: {ids}") from erro
    except repo.PrevisaoNaoValidada as erro:
        raise HTTPException(status_code=409, detail="A previsão de referência precisa estar aprovada") from erro
    except repo.JaPublicado as erro:
        raise HTTPException(status_code=409, detail="Este aviso já foi publicado") from erro


@router.get("/alertas", response_model=list[AlertaSaida], dependencies=[Depends(limite.consulta_publica)])
def listar_alertas(
    em_vigor: bool | None = Query(
        None, description="true: só os em vigor; false: só os encerrados ou expirados"
    ),
    microrregiao_id: int | None = Query(None, description="Só os alertas que cobrem a microrregião"),
    db: Session = Depends(get_db),
):
    """Alertas publicados, com suas microrregiões e ações, do mais grave para o menos grave e
    depois do mais recente para o mais antigo. Rascunhos nunca aparecem aqui."""
    return repo.listar(db, em_vigor, microrregiao_id)


@router.get("/central/alertas", response_model=list[AlertaCentral], dependencies=[Depends(acesso.consulta)])
def listar_alertas_da_central(db: Session = Depends(get_db)):
    """Todos os avisos, com rascunhos, autoria e envio simulado."""
    return repo.listar(db, com_rascunhos=True)


@router.post("/alertas", response_model=AlertaCentral, status_code=201)
def preparar_alerta(
    entrada: AlertaEntrada, db: Session = Depends(get_db), agente: Agente = Depends(acesso.revisao)
):
    """Grava um RASCUNHO. O aviso só aparece no app depois de POST /alertas/{id}/publicar."""
    alerta = _gravar(repo.criar, db, entrada, agente)
    return repo.buscar(db, alerta.id)


@router.put("/alertas/{alerta_id}", response_model=AlertaCentral)
def editar_rascunho(
    entrada: AlertaEntrada, alerta: Alerta = Depends(_alerta), db: Session = Depends(get_db),
    agente: Agente = Depends(acesso.revisao),
):
    _gravar(repo.editar, db, alerta, entrada, agente)
    return repo.buscar(db, alerta.id)


@router.delete("/alertas/{alerta_id}", status_code=204)
def descartar_rascunho(
    alerta: Alerta = Depends(_alerta), db: Session = Depends(get_db), agente: Agente = Depends(acesso.revisao)
):
    """Só rascunhos. Um aviso publicado é encerrado, não apagado."""
    _gravar(repo.descartar, db, alerta, agente)


@router.post("/alertas/{alerta_id}/publicar", response_model=AlertaCentral)
def publicar_alerta(
    _: ConfirmarPublicacao, alerta: Alerta = Depends(_alerta), db: Session = Depends(get_db),
    agente: Agente = Depends(acesso.publicacao),
):
    """Confirma o rascunho. O envio é SIMULADO: nenhuma mensagem, notificação ou som sai desta máquina."""
    envio = {"simulado": True, "em": datetime.now(timezone.utc).isoformat(), "canais": ["app"],
             "microrregioes": len(alerta.microrregioes),
             "nota": "Envio simulado. Nenhuma notificação, SMS ou sirene foi acionada."}
    _gravar(repo.publicar, db, alerta, agente, envio)
    return repo.buscar(db, alerta.id)


@router.get("/alertas/areas-sugeridas", response_model=list[AreaSugerida], dependencies=[Depends(acesso.consulta)])
def areas_sugeridas(
    previsao_id: int = Query(..., description="Previsão aprovada cuja mancha define as áreas"),
    db: Session = Depends(get_db),
):
    """Microrregiões atingidas pela mancha da previsão, com a ação mais grave em cada uma."""
    previsao = db.get(Previsao, previsao_id)
    if previsao is None:
        raise HTTPException(status_code=404, detail="Previsão não encontrada")
    if previsao.status != StatusPrevisao.aprovada:
        raise HTTPException(status_code=409, detail="Só uma previsão aprovada pode sugerir áreas para um aviso")
    return repo.areas_sugeridas(db, previsao_id)


@router.get("/alertas/{alerta_id}", response_model=AlertaSaida, dependencies=[Depends(limite.consulta_publica)])
def buscar_alerta(alerta_id: int, db: Session = Depends(get_db)):
    alerta = repo.buscar(db, alerta_id)
    if alerta is None or alerta.rascunho:
        raise HTTPException(status_code=404, detail="Alerta não encontrado")
    return alerta


@router.post("/alertas/{alerta_id}/encerrar", response_model=AlertaCentral)
def encerrar_alerta(
    alerta: Alerta = Depends(_alerta), db: Session = Depends(get_db), agente: Agente = Depends(acesso.publicacao)
):
    """Tira o alerta do app (ele continua no histórico)."""
    if alerta.rascunho:
        raise HTTPException(status_code=409, detail="Rascunho não publicado: descarte em vez de encerrar")
    try:
        repo.encerrar(db, alerta, agente)
    except repo.JaEncerrado as erro:
        raise HTTPException(status_code=409, detail="Este alerta já foi encerrado") from erro
    return repo.buscar(db, alerta.id)
