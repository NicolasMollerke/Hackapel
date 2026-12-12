from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.repositories import microrregioes_repositories as repo
from app.schemas.microrregiao import MicrorregiaoResumo

router = APIRouter(tags=["microrregiões"])


@router.get("/microrregioes", response_model=list[MicrorregiaoResumo])
def listar_microrregioes(db: Session = Depends(get_db)):
    """Microrregiões de Pelotas, sem geometria."""
    return repo.listar(db)


@router.get("/microrregioes/geojson")
def microrregioes_geojson(db: Session = Depends(get_db)):
    """Microrregiões em GeoJSON com geometria simplificada, para o mapa."""
    return repo.geojson(db)
