from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.previsao import Acao, CenarioDique, OrigemPrevisao, StatusPrevisao
from app.repositories import mare_repositories
from app.repositories import previsoes_repositories as repo
from app.schemas.mare import ImpactoBairroSaida
from app.schemas.previsao import PrevisaoSaida

router = APIRouter(tags=["previsões"])


@router.get("/previsoes", response_model=list[PrevisaoSaida])
def listar_previsoes(
    status: StatusPrevisao | None = None,
    origem: OrigemPrevisao | None = None,
    cenario_dique: CenarioDique | None = None,
    horizonte_dias: int | None = Query(None, ge=0, le=3),
    db: Session = Depends(get_db),
):
    """Lista as previsões, da mais recente para a mais antiga. Filtros opcionais por status,
    origem (cenario_cotas, modelo_mare), cenário do dique (resiste, falha) e horizonte (0 a 3 dias)."""
    return repo.listar(db, status, origem, cenario_dique, horizonte_dias)


@router.get("/previsoes/{previsao_id}", response_model=PrevisaoSaida)
def buscar_previsao(previsao_id: int, db: Session = Depends(get_db)):
    previsao = repo.buscar(db, previsao_id)
    if previsao is None:
        raise HTTPException(status_code=404, detail="Previsão não encontrada")
    return previsao


@router.get("/previsoes/{previsao_id}/impactos-bairro", response_model=list[ImpactoBairroSaida])
def impactos_por_bairro(previsao_id: int, db: Session = Depends(get_db)):
    """Domicílios atingidos por bairro no nível central da previsão, do maior para o menor."""
    if repo.buscar(db, previsao_id) is None:
        raise HTTPException(status_code=404, detail="Previsão não encontrada")
    return mare_repositories.impactos_bairro(db, previsao_id)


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
