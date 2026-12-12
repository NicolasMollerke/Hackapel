from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.repositories import alertas_repositories as repo
from app.schemas.alerta import AlertaSaida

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


@router.get("/alertas/{alerta_id}", response_model=AlertaSaida)
def buscar_alerta(alerta_id: int, db: Session = Depends(get_db)):
    alerta = repo.buscar(db, alerta_id)
    if alerta is None:
        raise HTTPException(status_code=404, detail="Alerta não encontrado")
    return alerta
