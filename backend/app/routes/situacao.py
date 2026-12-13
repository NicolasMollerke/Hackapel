from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config.canal import cota_atencao_canal_m
from app.config.database import get_db
from app.models.leitura import EstacaoNivel
from app.repositories import alertas_repositories as alertas_repo
from app.repositories import leituras_repositories as leituras_repo
from app.repositories import microrregioes_repositories as microrregioes_repo
from app.repositories import publicacoes_repositories as publicacoes_repo
from app.schemas.situacao import CanalSituacao, MicrorregiaoSituacao, SituacaoSaida
from app.services import limite

router = APIRouter(tags=["situação"])


@router.get("/situacao", response_model=SituacaoSaida, dependencies=[Depends(limite.consulta_publica)])
def situacao(
    lat: float | None = Query(None, ge=-90, le=90),
    lon: float | None = Query(None, ge=-180, le=180),
    db: Session = Depends(get_db),
):
    """Situação para o usuário: microrregião onde ele está, a ação mais grave dos
    alertas em vigor nela e o nível do Canal São Gonçalo (atual, previsto e cota)."""
    if (lat is None) != (lon is None):
        raise HTTPException(status_code=422, detail="Informe lat e lon juntos (ou nenhum dos dois)")

    microrregiao = None
    acao = alerta_id = None
    if lat is not None and lon is not None:
        microrregiao = microrregioes_repo.na_posicao(db, lat, lon)
        if microrregiao is not None:
            mais_grave = alertas_repo.acao_mais_grave_em_vigor(db, microrregiao.id)
            if mais_grave is not None:
                acao, alerta_id = mais_grave

    leitura = leituras_repo.ultima(db, EstacaoNivel.canal_sao_goncalo)
    # O mesmo mapa publicado que o app mostra: aprovar sem publicar não muda a situação.
    publicacao = publicacoes_repo.vigente(db)
    previsao = publicacao.previsao if publicacao else None

    return SituacaoSaida(
        microrregiao=(
            MicrorregiaoSituacao(
                id=microrregiao.id, nome=microrregiao.nome, macrorregiao=microrregiao.macrorregiao
            )
            if microrregiao
            else None
        ),
        acao=acao,
        alerta_id=alerta_id,
        canal=CanalSituacao(
            nivel_atual_m=leitura.nivel_m if leitura else None,
            medido_em=leitura.medido_em if leitura else None,
            fonte=leitura.fonte if leitura else None,
            referencia_atual=leitura.referencia if leitura else None,
            referencia_previsto=previsao.referencia if previsao else None,
            alvo_em=previsao.alvo_em if previsao else None,
            publicacao_id=publicacao.id if publicacao else None,
            nivel_previsto_m=previsao.nivel_canal_m if previsao else None,
            horizonte_horas=previsao.horizonte_horas if previsao else None,
            cota_atencao_m=cota_atencao_canal_m(),
        ),
    )
