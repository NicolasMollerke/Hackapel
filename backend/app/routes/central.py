"""Consulta interna da central (com sessão) e publicação do mapa."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.agente import Agente
from app.models.execucao import ExecucaoModelo
from app.models.previsao import Previsao
from app.models.publicacao import Publicacao
from app.repositories import mare_repositories
from app.repositories import publicacoes_repositories as publicacoes
from app.schemas.central import (
    CapacidadesSaida, ExecucaoCentral, PublicacaoEntrada, PublicacaoSaida, RetiradaEntrada, RodadaSaida, SimulacaoEntrada,
)
from app.services import acesso, motor, tarefas
from app.services.central import montar_rodada

SEM_AJUSTE = "Este servidor não calcula ajustes: use a central local"
SEM_RODADA = "Este servidor não roda o modelo. A rodada vem do agendamento diário"
SEM_TREINO = "Treino disponível só na central local"

router = APIRouter(tags=["central"], dependencies=[Depends(acesso.consulta)])


@router.get("/capacidades", response_model=CapacidadesSaida)
def capacidades():
    """O que este servidor consegue fazer, sem tentar fazer. A tela explica o motivo antes de abrir o formulário."""
    sem_motor = motor.motivo_indisponivel()
    roda = tarefas.ligado() and sem_motor is None
    falta = tarefas.falta_para_treinar() if roda else SEM_TREINO
    return {
        "ajuste": {"disponivel": sem_motor is None, "motivo": sem_motor and SEM_AJUSTE},
        "rodar_modelo": {"disponivel": roda, "motivo": None if roda else SEM_RODADA},
        "treino": {"disponivel": falta is None, "motivo": falta},
        "detalhe": sem_motor,
    }


@router.get("/rodadas", response_model=list[ExecucaoCentral])
def listar_rodadas(
    limite: int = Query(60, ge=1, le=500), todas_versoes: bool = False, db: Session = Depends(get_db)
):
    """Tentativas de rodar o modelo, com sucesso ou erro, da mais recente para a mais antiga."""
    return mare_repositories.rodadas(db, limite, todas_versoes)


@router.get("/rodadas/{execucao_id}", response_model=RodadaSaida)
def buscar_rodada(execucao_id: int, db: Session = Depends(get_db)):
    """Uma rodada por inteiro: todos os horizontes e cenários, com P05, P50, P95 e média."""
    execucao = db.get(ExecucaoModelo, execucao_id)
    if execucao is None:
        raise HTTPException(status_code=404, detail="Rodada não encontrada")
    return montar_rodada(execucao, mare_repositories.painel(db, execucao_id) or None,
                         mare_repositories.previsoes_da_execucao(db, execucao_id))


@router.get("/publicacoes", response_model=list[PublicacaoSaida])
def listar_publicacoes(db: Session = Depends(get_db)):
    return publicacoes.listar(db)


@router.post("/publicacoes", response_model=PublicacaoSaida, status_code=201)
def publicar_mapa(
    entrada: PublicacaoEntrada, db: Session = Depends(get_db), agente: Agente = Depends(acesso.publicacao)
):
    """Libera UMA previsão aprovada para o mapa da população. A anterior fica como substituída."""
    previsao = db.get(Previsao, entrada.previsao_id)
    if previsao is None:
        raise HTTPException(status_code=404, detail="Previsão não encontrada")
    try:
        return publicacoes.publicar(db, previsao, agente, entrada.justificativa.strip(), entrada.validade_horas,
                                    entrada.aceitar_antiga)
    except publicacoes.NaoPublicavel as erro:
        raise HTTPException(status_code=409, detail=str(erro)) from erro


@router.post("/publicacoes/{publicacao_id}/retirar", response_model=PublicacaoSaida)
def retirar_mapa(
    publicacao_id: int, entrada: RetiradaEntrada, db: Session = Depends(get_db),
    agente: Agente = Depends(acesso.publicacao),
):
    """Tira o mapa do app antes do fim da validade e, se pedido, encerra os avisos ligados a ele."""
    publicacao = db.get(Publicacao, publicacao_id)
    if publicacao is None:
        raise HTTPException(status_code=404, detail="Publicação não encontrada")
    try:
        publicacoes.retirar(db, publicacao, agente, entrada.motivo.strip(), entrada.encerrar_avisos)
    except publicacoes.NaoPublicavel as erro:
        raise HTTPException(status_code=409, detail=str(erro)) from erro
    return publicacao


@router.post("/simulacoes")
def simular(entrada: SimulacaoEntrada, db: Session = Depends(get_db)):
    """Compara dois cenários no mesmo nível, régua, chuva e bombas. É simulação: não vira previsão,
    não entra na fila e não pode ser publicada."""
    base = {"nivel": entrada.nivel_m, "regua": entrada.referencia.value, "chuva_mm": entrada.chuva_mm,
            "bombas": entrada.bombas}
    a, b = motor.calcular(db, [{**base, "cenario": entrada.cenario_a}, {**base, "cenario": entrada.cenario_b}])
    db.commit()  # só o cache
    return {"simulacao": True, "a": motor.para_api(a), "b": motor.para_api(b), "diferencas": motor.comparar(a, b)}
