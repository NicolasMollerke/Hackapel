from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.execucao import ExecucaoModelo
from app.models.previsao import Acao, CenarioDique, OrigemPrevisao, StatusPrevisao
from app.repositories import mare_repositories
from app.repositories import previsoes_repositories as repo
from app.repositories import revisoes_repositories
from app.schemas.mare import ImpactoBairroSaida
from app.schemas.painel import PrevisaoAtual
from app.schemas.previsao import PrevisaoSaida
from app.schemas.revisao import RevisaoEntrada, RevisaoSaida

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


# Antes de /previsoes/{previsao_id}: senão "atual" seria lido como id.
@router.get("/previsoes/atual", response_model=PrevisaoAtual)
def previsao_atual(
    cenario_dique: CenarioDique = CenarioDique.resiste,
    horizonte_dias: int = Query(0, ge=0, le=3),
    db: Session = Depends(get_db),
):
    """Previsão do MARÉ do cenário e horizonte pedidos (padrão: dique resiste, hoje).

    Vem da execução mais recente que tenha previsões aprovadas ou ajustadas; se nenhuma
    tiver, da execução mais recente do MARÉ. `validada` diz se ESTA previsão foi aprovada
    ou ajustada.
    """
    execucao_id = mare_repositories.execucao_atual_mare(db)
    if execucao_id is None:
        raise HTTPException(status_code=404, detail="Nenhuma previsão do modelo MARÉ ainda")
    mesmas = [p for p in mare_repositories.previsoes_da_execucao(db, execucao_id) if p.horizonte_dias == horizonte_dias]
    previsao = next((p for p in mesmas if p.cenario_dique == cenario_dique), None)
    if previsao is None:
        raise HTTPException(status_code=404, detail="Previsão não encontrada para este cenário e horizonte")
    por_cenario = {p.cenario_dique.value: p for p in mesmas}
    return {
        "previsao": previsao,
        "validada": previsao.status in (StatusPrevisao.aprovada, StatusPrevisao.ajustada),
        "execucao": db.get(ExecucaoModelo, execucao_id),
        "domicilios": {c.value: getattr(por_cenario.get(c.value), "domicilios_atingidos", None) for c in CenarioDique},
        "cenarios": [
            {"id": p.id, "cenario_dique": p.cenario_dique, "status": p.status,
             "domicilios_atingidos": p.domicilios_atingidos}
            for p in mesmas
        ],
    }


@router.post("/previsoes/{previsao_id}/revisao", response_model=RevisaoSaida, status_code=201)
def revisar_previsao(previsao_id: int, entrada: RevisaoEntrada, db: Session = Depends(get_db)):
    """Registra a decisão da Defesa Civil (aprovar, ajustar ou rejeitar) sobre UMA previsão e
    atualiza o status dela (aprovada, ajustada ou rejeitada). As demais não mudam.
    Uma previsão já revisada não pode ser revisada de novo (409)."""
    previsao = repo.buscar(db, previsao_id)
    if previsao is None:
        raise HTTPException(status_code=404, detail="Previsão não encontrada")
    try:
        revisao = revisoes_repositories.revisar(db, previsao, entrada)
    except revisoes_repositories.JaRevisada:
        raise HTTPException(status_code=409, detail="Esta previsão já foi revisada") from None
    campos = {c: getattr(revisao, c) for c in RevisaoSaida.model_fields if c != "status_previsao"}
    return {**campos, "status_previsao": previsao.status}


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
