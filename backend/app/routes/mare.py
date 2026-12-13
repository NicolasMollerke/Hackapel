from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.repositories import mare_repositories as repo
from app.schemas.mare import AlertaTempoSaida, ExecucaoSaida
from app.schemas.painel import DiaTempo
from app.services import acesso
from app.services.painel import dias_de_tempo

# Estas rotas só LEEM o que scripts/rodar_mare.py gravou: nenhuma importa o modelo.
router = APIRouter(tags=["modelo MARÉ"])

FUSO = ZoneInfo("America/Sao_Paulo")


@router.get("/execucoes/ultima", response_model=ExecucaoSaida, dependencies=[Depends(acesso.consulta)])
def ultima_execucao(db: Session = Depends(get_db)):
    """A execução mais recente do modelo (sucesso ou erro), sem o painel completo."""
    execucao = repo.ultima_execucao(db)
    if execucao is None:
        raise HTTPException(status_code=404, detail="O modelo ainda não rodou")
    return execucao


@router.get("/execucoes/{execucao_id}/painel", dependencies=[Depends(acesso.consulta)])
def painel_da_execucao(execucao_id: int, db: Session = Depends(get_db)):
    """O painel.json gerado pelo modelo nesta execução."""
    painel = repo.painel(db, execucao_id)
    if painel is False:
        raise HTTPException(status_code=404, detail="Execução não encontrada")
    if painel is None:
        raise HTTPException(status_code=404, detail="Esta execução não tem painel (terminou com erro)")
    return painel


@router.get("/tempo/alertas", response_model=list[AlertaTempoSaida])
def alertas_de_tempo(dias: int = Query(7, ge=1, le=7), db: Session = Depends(get_db)):
    """Alertas de tempo severo da execução mais recente com sucesso, de hoje (Brasília) a hoje + dias - 1.

    Dados meteorológicos: Open-Meteo.com (CC BY 4.0).
    """
    execucao = repo.ultima_execucao(db, so_sucesso=True)
    if execucao is None:
        raise HTTPException(status_code=404, detail="O modelo ainda não rodou com sucesso")
    return repo.alertas_tempo(db, execucao.id, datetime.now(FUSO).date(), dias)


@router.get("/suscetibilidade/geojson")
def suscetibilidade(db: Session = Depends(get_db)):
    """Blocos de 128 m com a suscetibilidade a alagamento, da versão do modelo usada na
    execução mais recente com sucesso (os blocos não dependem da chuva nem da régua)."""
    execucao = repo.ultima_execucao(db, so_sucesso=True)
    if execucao is None or execucao.versao_modelo is None:
        raise HTTPException(status_code=404, detail="O modelo ainda não rodou com sucesso")
    return repo.suscetibilidade_geojson(db, execucao.versao_modelo)


@router.get("/tempo/previsao", response_model=list[DiaTempo])
def previsao_do_tempo(dias: int = Query(7, ge=1, le=7), db: Session = Depends(get_db)):
    """Valores por dia (chuva, rajada, máxima, mínima, chance de trovoada e pior nível), lidos do
    painel.json da execução mais recente com sucesso, de hoje (Brasília) a hoje + dias - 1.
    chuva_max_1h_mm sai do texto do alerta de chuva, em mm inteiros; null quando o texto não traz.

    Dados meteorológicos: Open-Meteo.com (CC BY 4.0).
    """
    execucao = repo.ultima_execucao(db, so_sucesso=True)
    painel = repo.painel(db, execucao.id) if execucao is not None else None
    if not painel:
        raise HTTPException(status_code=404, detail="O modelo ainda não rodou com sucesso")
    return dias_de_tempo(painel, datetime.now(FUSO).date(), dias)
