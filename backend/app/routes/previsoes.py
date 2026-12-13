from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.agente import Agente
from app.models.execucao import ExecucaoModelo
from app.models.previsao import DIQUE_PARA_CENARIO, Acao, CenarioDique, OrigemPrevisao, Previsao, StatusPrevisao
from app.repositories import mare_repositories, publicacoes_repositories, revisoes_repositories
from app.repositories import previsoes_repositories as repo
from app.schemas.central import DetalhesPrevisao
from app.schemas.mare import ImpactoBairroSaida
from app.schemas.painel import PrevisaoAtual
from app.schemas.previsao import PrevisaoSaida
from app.schemas.revisao import AjusteEntrada, RevisaoEntrada, RevisaoSaida
from app.services import acesso, motor
from app.services.central import detalhes_da_previsao

router = APIRouter(tags=["previsões"])

Cenario = Literal["A", "B", "C", "D", "E", "F", "G"]


def _previsao(previsao_id: int, db: Session = Depends(get_db)) -> Previsao:
    previsao = repo.buscar(db, previsao_id)
    if previsao is None:
        raise HTTPException(status_code=404, detail="Previsão não encontrada")
    return previsao


def _previsao_liberada(
    previsao: Previsao = Depends(_previsao), db: Session = Depends(get_db),
    agente: Agente | None = Depends(acesso.agente_opcional),
) -> Previsao:
    """A central vê qualquer previsão; a população, só a que está publicada agora."""
    if agente is None:
        vigente = publicacoes_repositories.vigente(db)
        if vigente is None or vigente.previsao_id != previsao.id:
            raise HTTPException(status_code=404, detail="Previsão não publicada")
    return previsao


@router.get("/previsoes", response_model=list[PrevisaoSaida], dependencies=[Depends(acesso.consulta)])
def listar_previsoes(
    status: StatusPrevisao | None = None,
    origem: OrigemPrevisao | None = None,
    cenario_dique: CenarioDique | None = None,
    cenario: Cenario | None = None,
    horizonte_dias: int | None = Query(None, ge=0, le=7),
    horizonte_horas: int | None = Query(None, ge=0, le=168),
    execucao_id: int | None = None,
    limite: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    """Lista as previsões, da mais recente para a mais antiga. O horizonte é em horas; `horizonte_dias`
    e `cenario_dique` (resiste = A, falha = D) são os filtros antigos e continuam valendo."""
    return repo.listar(db, status, origem, cenario_dique, horizonte_dias, horizonte_horas, cenario, execucao_id, limite)


# Antes de /previsoes/{previsao_id}: senão "atual" seria lido como id.
@router.get("/previsoes/atual", response_model=PrevisaoAtual)
def previsao_atual(
    cenario_dique: CenarioDique = CenarioDique.resiste,
    horizonte_dias: int = Query(0, ge=0, le=7),
    db: Session = Depends(get_db),
):
    """A previsão PUBLICADA, se for exatamente a do cenário e horizonte pedidos; senão, 404.

    Mantida para o app já instalado. Aprovar uma previsão não libera outra da mesma rodada, e
    aprovar não publica. O app novo usa GET /publico/mapa.
    """
    vigente = publicacoes_repositories.vigente(db)
    previsao = vigente.previsao if vigente else None
    if (previsao is None or previsao.cenario != DIQUE_PARA_CENARIO[cenario_dique]
            or previsao.horizonte_horas != horizonte_dias * 24):
        raise HTTPException(status_code=404, detail="Nenhuma previsão publicada para este cenário e horizonte")
    return {
        "previsao": previsao,
        "validada": True,
        "execucao": db.get(ExecucaoModelo, previsao.execucao_id),
        "domicilios": {c.value: previsao.domicilios_atingidos if c == cenario_dique else None for c in CenarioDique},
        "cenarios": [{"id": previsao.id, "cenario_dique": cenario_dique, "status": previsao.status,
                      "domicilios_atingidos": previsao.domicilios_atingidos}],
    }


@router.post("/previsoes/{previsao_id}/ajuste/previa", dependencies=[Depends(acesso.revisao)])
def previa_do_ajuste(entrada: AjusteEntrada, previsao: Previsao = Depends(_previsao), db: Session = Depends(get_db)):
    """Recalcula mancha, microrregiões, domicílios e infraestrutura SEM gravar decisão nenhuma."""
    if entrada.vazio():
        raise HTTPException(status_code=422, detail="Informe nível, cenário, chuva ou bombas")
    try:
        original, ajustada, diferencas = revisoes_repositories.calcular_ajuste(db, previsao, entrada)
    except revisoes_repositories.NaoRevisavel as erro:
        raise HTTPException(status_code=409, detail=str(erro)) from erro
    db.commit()  # só o cache dos cálculos
    return {"original": motor.para_api(original), "ajustada": motor.para_api(ajustada), "diferencas": diferencas}


@router.post("/previsoes/{previsao_id}/revisao", response_model=RevisaoSaida, status_code=201)
def revisar_previsao(
    entrada: RevisaoEntrada, previsao: Previsao = Depends(_previsao), db: Session = Depends(get_db),
    agente: Agente = Depends(acesso.revisao),
):
    """Registra a decisão da Defesa Civil (aprovar, ajustar ou rejeitar) sobre UMA previsão. As demais
    não mudam e nada é publicado. Ajustar cria uma versão derivada, recalculada e já aprovada.
    Uma previsão já revisada não pode ser revisada de novo (409)."""
    try:
        revisao = revisoes_repositories.revisar(db, previsao, entrada, agente)
    except revisoes_repositories.JaRevisada:
        raise HTTPException(status_code=409, detail="Esta previsão já foi revisada") from None
    except revisoes_repositories.NaoRevisavel as erro:
        raise HTTPException(status_code=409, detail=str(erro)) from erro
    campos = {c: getattr(revisao, c) for c in RevisaoSaida.model_fields if c != "status_previsao"}
    return {**campos, "status_previsao": previsao.status}


@router.get("/previsoes/{previsao_id}", response_model=PrevisaoSaida)
def buscar_previsao(previsao: Previsao = Depends(_previsao_liberada)):
    return previsao


@router.get("/previsoes/{previsao_id}/detalhes", response_model=DetalhesPrevisao,
            dependencies=[Depends(acesso.consulta)])
def detalhes(previsao: Previsao = Depends(_previsao), db: Session = Depends(get_db)):
    """Microrregiões, infraestrutura e notas da previsão (as que o v2 calcula)."""
    return detalhes_da_previsao(db, previsao)


@router.get("/previsoes/{previsao_id}/impactos-bairro", response_model=list[ImpactoBairroSaida])
def impactos_por_bairro(previsao: Previsao = Depends(_previsao_liberada), db: Session = Depends(get_db)):
    """Domicílios atingidos por bairro no nível central da previsão, do maior para o menor."""
    return mare_repositories.impactos_bairro(db, previsao.id)


@router.get("/previsoes/{previsao_id}/areas")
def areas_da_previsao(
    acao: Acao | None = None, previsao: Previsao = Depends(_previsao_liberada), db: Session = Depends(get_db)
):
    """Áreas da previsão em GeoJSON. Filtro opcional por ação (evacuar, preparar_saida, atencao)."""
    return repo.areas_geojson(db, previsao.id, acao)


@router.get("/areas/{area_id}", dependencies=[Depends(acesso.consulta)])
def buscar_area(area_id: int, db: Session = Depends(get_db)):
    """Uma área em GeoJSON."""
    area = repo.buscar_area_geojson(db, area_id)
    if area is None:
        raise HTTPException(status_code=404, detail="Área não encontrada")
    return area
