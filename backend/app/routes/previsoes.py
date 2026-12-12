from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.previsao import Acao, StatusPrevisao
from app.repositories import previsoes_repositories as repo
from app.schemas.previsao import PrevisaoSaida

router = APIRouter(tags=["previsões"])


@router.get("/previsoes", response_model=list[PrevisaoSaida])
def listar_previsoes(status: StatusPrevisao | None = None, db: Session = Depends(get_db)):
    """Lista as previsões, da mais recente para a mais antiga. Filtro opcional por status."""
    return repo.listar(db, status)


@router.get("/previsoes/{previsao_id}", response_model=PrevisaoSaida)
def buscar_previsao(previsao_id: int, db: Session = Depends(get_db)):
    previsao = repo.buscar(db, previsao_id)
    if previsao is None:
        raise HTTPException(status_code=404, detail="Previsão não encontrada")
    return previsao


@router.get("/previsoes/{previsao_id}/areas")
def areas_da_previsao(previsao_id: int, acao: Acao | None = None, db: Session = Depends(get_db)):
    """Áreas da previsão em GeoJSON. Filtro opcional por ação (evacuar, preparar_saida, atencao)."""
    if repo.buscar(db, previsao_id) is None:
        raise HTTPException(status_code=404, detail="Previsão não encontrada")
    return repo.areas_geojson(db, previsao_id, acao)


@router.get("/areas/{area_id}")
def buscar_area(area_id: int, db: Session = Depends(get_db)):
    """Uma área em GeoJSON."""
    area = repo.buscar_area_geojson(db, area_id)
    if area is None:
        raise HTTPException(status_code=404, detail="Área não encontrada")
    return area
