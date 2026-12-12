from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.alerta import Alerta
from app.models.previsao import Previsao
from app.repositories import alertas_repositories as repo
from app.schemas.alerta import AlertaEntrada, AlertaSaida, AreaSugerida

router = APIRouter(tags=["alertas"])


@router.get("/alertas", response_model=list[AlertaSaida])
def listar_alertas(
    em_vigor: bool | None = Query(
        None, description="true: só os em vigor; false: só os encerrados ou expirados"
    ),
    microrregiao_id: int | None = Query(None, description="Só os alertas que cobrem a microrregião"),
    db: Session = Depends(get_db),
):
    """Alertas com suas microrregiões e ações, do mais grave para o menos grave e
    depois do mais recente para o mais antigo."""
    return repo.listar(db, em_vigor, microrregiao_id)


@router.post("/alertas", response_model=AlertaSaida, status_code=201)
def emitir_alerta(entrada: AlertaEntrada, db: Session = Depends(get_db)):
    """Publica um alerta da Defesa Civil: ele aparece no app assim que é gravado."""
    try:
        alerta = repo.criar(db, entrada)
    except repo.MicrorregioesInexistentes as erro:
        ids = ", ".join(str(i) for i in erro.ids)
        raise HTTPException(status_code=422, detail=f"Microrregiões inexistentes: {ids}") from erro
    except repo.PrevisaoNaoValidada as erro:
        raise HTTPException(
            status_code=409, detail="A previsão de referência precisa estar aprovada ou ajustada"
        ) from erro
    return repo.buscar(db, alerta.id)


@router.get("/alertas/areas-sugeridas", response_model=list[AreaSugerida])
def areas_sugeridas(
    previsao_id: int = Query(..., description="Previsão cuja mancha define as áreas"),
    db: Session = Depends(get_db),
):
    """Microrregiões atingidas pela mancha da previsão, com a ação mais grave em cada uma."""
    if db.get(Previsao, previsao_id) is None:
        raise HTTPException(status_code=404, detail="Previsão não encontrada")
    return repo.areas_sugeridas(db, previsao_id)


@router.get("/alertas/{alerta_id}", response_model=AlertaSaida)
def buscar_alerta(alerta_id: int, db: Session = Depends(get_db)):
    alerta = repo.buscar(db, alerta_id)
    if alerta is None:
        raise HTTPException(status_code=404, detail="Alerta não encontrado")
    return alerta


@router.post("/alertas/{alerta_id}/encerrar", response_model=AlertaSaida)
def encerrar_alerta(alerta_id: int, db: Session = Depends(get_db)):
    """Tira o alerta do app (ele continua no histórico)."""
    alerta = db.get(Alerta, alerta_id)
    if alerta is None:
        raise HTTPException(status_code=404, detail="Alerta não encontrado")
    try:
        repo.encerrar(db, alerta)
    except repo.JaEncerrado as erro:
        raise HTTPException(status_code=409, detail="Este alerta já foi encerrado") from erro
    return repo.buscar(db, alerta_id)
