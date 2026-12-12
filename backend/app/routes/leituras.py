from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.leitura import EstacaoNivel
from app.repositories import leituras_repositories as repo
from app.schemas.leitura import LeituraSaida
from app.schemas.mare import ReguaEntrada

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


@router.post("/regua", response_model=LeituraSaida, status_code=201)
def informar_regua(entrada: ReguaEntrada, db: Session = Depends(get_db)):
    """A Defesa Civil informa o nível da régua do Canal São Gonçalo.

    Só grava a leitura em leituras_nivel: o modelo NÃO roda aqui (é pesado para a API).
    A próxima execução de scripts/rodar_mare.py (agendada ou manual) usa esta leitura.
    """
    return repo.criar(
        db, EstacaoNivel.canal_sao_goncalo, entrada.nivel_m, entrada.fonte, entrada.medido_em
    )
