from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.leitura import EstacaoNivel
from app.repositories import leituras_repositories as repo
from app.schemas.leitura import LeituraSaida

router = APIRouter(tags=["leituras"])


@router.get("/leituras/ultima", response_model=LeituraSaida)
def ultima_leitura(
    estacao: EstacaoNivel = EstacaoNivel.canal_sao_goncalo, db: Session = Depends(get_db)
):
    """Leitura de nível mais recente da estação."""
    leitura = repo.ultima(db, estacao)
    if leitura is None:
        raise HTTPException(status_code=404, detail="Nenhuma leitura para esta estação")
    return leitura
