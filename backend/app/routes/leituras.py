from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.agente import Agente
from app.models.leitura import EstacaoNivel, Referencia
from app.repositories import leituras_repositories as repo
from app.schemas.leitura import LeituraSaida
from app.schemas.mare import ReguaEntrada
from app.services import acesso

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
def informar_regua(
    entrada: ReguaEntrada, db: Session = Depends(get_db), agente: Agente = Depends(acesso.revisao)
):
    """A Defesa Civil informa o nível da régua do Canal São Gonçalo.

    Só grava a leitura em leituras_nivel: o modelo NÃO roda aqui (é pesado para a API).
    A próxima execução de scripts/rodar_mare.py (agendada ou manual) usa esta leitura.
    """
    acesso.auditar(db, agente, "leitura_informada", "leitura", None, nivel_m=float(entrada.nivel_m),
                   referencia=entrada.referencia.value, fonte=entrada.fonte)
    return repo.criar(
        db, EstacaoNivel.canal_sao_goncalo, entrada.nivel_m, entrada.fonte, entrada.medido_em,
        entrada.observacao, entrada.referencia.value, agente.id,
    )


@router.get("/regua/historico", response_model=list[LeituraSaida])
def historico_da_regua(
    dias: int = Query(30, ge=1, le=365),
    referencia: Referencia | None = Query(None, description="Só uma régua; níveis de réguas diferentes não se comparam"),
    db: Session = Depends(get_db),
):
    """Leituras da régua do Canal São Gonçalo nos últimos `dias` dias, da mais antiga para a mais recente."""
    desde = datetime.now(timezone.utc) - timedelta(days=dias)
    return repo.historico(db, EstacaoNivel.canal_sao_goncalo, desde, referencia.value if referencia else None)
