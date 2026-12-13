"""Histórico, agentes e configurações."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.agente import Agente, EventoAuditoria, Perfil, SessaoAgente
from app.models.operacoes import Configuracao
from app.schemas import operacoes as s
from app.services import acesso, configuracoes

router = APIRouter(tags=["sistema"], dependencies=[Depends(acesso.consulta)])


@router.get("/auditoria", response_model=list[s.EventoSaida])
def historico(
    entidade: str | None = None, entidade_id: str | None = None, acao: str | None = None, agente: str | None = None,
    desde: AwareDatetime | None = None, ate: AwareDatetime | None = None, antes_de: int | None = None,
    limite: int = Query(200, ge=1, le=5000), db: Session = Depends(get_db),
):
    """Do mais recente para o mais antigo. Para a página seguinte, `antes_de` = último id recebido."""
    e = EventoAuditoria
    regras = [(entidade, e.entidade == entidade), (entidade_id, e.entidade_id == entidade_id), (acao, e.acao == acao),
              (agente, e.agente_nome == agente), (desde, e.quando >= desde if desde else None),
              (ate, e.quando <= ate if ate else None), (antes_de, e.id < antes_de if antes_de else None)]
    return db.scalars(select(e).where(*(r for valor, r in regras if valor is not None))
                      .order_by(e.id.desc()).limit(limite)).all()


# ---- Agentes


@router.get("/agentes", response_model=list[s.AgenteLista])
def listar_agentes(db: Session = Depends(get_db), _: Agente = Depends(acesso.administracao)):
    return db.scalars(select(Agente).order_by(Agente.nome)).all()


@router.post("/agentes", response_model=s.AgenteLista, status_code=201)
def criar_agente(entrada: s.AgenteEntrada, db: Session = Depends(get_db), eu: Agente = Depends(acesso.administracao)):
    novo = Agente(usuario=entrada.usuario, nome=entrada.nome, perfil=Perfil(entrada.perfil),
                  senha_hash=acesso.gerar_hash(entrada.senha))
    db.add(novo)
    try:
        db.flush()
    except IntegrityError as erro:
        db.rollback()
        raise HTTPException(status_code=409, detail="Já existe um agente com este usuário") from erro
    acesso.auditar(db, eu, "agente_criado", "agente", novo.id, usuario=novo.usuario, perfil=entrada.perfil)
    db.commit()
    return novo


@router.patch("/agentes/{agente_id}", response_model=s.AgenteLista)
def mudar_agente(
    agente_id: int, entrada: s.AgenteMudanca, db: Session = Depends(get_db), eu: Agente = Depends(acesso.administracao)
):
    """Trocar a senha ou desativar encerra as sessões abertas da pessoa."""
    a = db.get(Agente, agente_id)
    if a is None:
        raise HTTPException(status_code=404, detail="Agente não encontrado")
    perde_acesso = entrada.ativo is False or (entrada.perfil and entrada.perfil != Perfil.administracao.value)
    # Quem administra não tira o próprio acesso: assim sempre sobra alguém com perfil de administração.
    if a.id == eu.id and perde_acesso:
        raise HTTPException(status_code=409, detail="Você não pode tirar o seu próprio acesso de administração")
    mudou = {}
    for campo in ("nome", "perfil", "ativo"):
        valor = getattr(entrada, campo)
        if valor is not None:
            setattr(a, campo, Perfil(valor) if campo == "perfil" else valor)
            mudou[campo] = valor
    if entrada.senha:
        a.senha_hash = acesso.gerar_hash(entrada.senha)
        mudou["senha"] = "trocada"
    if entrada.senha or entrada.ativo is False:
        db.execute(delete(SessaoAgente).where(SessaoAgente.agente_id == a.id))
    acesso.auditar(db, eu, "agente_mudou", "agente", a.id, usuario=a.usuario, **mudou)
    db.commit()
    return a


# ---- Configurações


@router.get("/configuracoes", response_model=list[s.ConfiguracaoSaida])
def ler_configuracoes(db: Session = Depends(get_db)):
    return configuracoes.todas(db)


@router.put("/configuracoes/{chave}", response_model=list[s.ConfiguracaoSaida])
def mudar_configuracao(
    chave: str, entrada: s.ConfiguracaoEntrada, db: Session = Depends(get_db),
    eu: Agente = Depends(acesso.administracao),
):
    opcao = configuracoes.OPCOES.get(chave)
    if opcao is None:
        raise HTTPException(status_code=404, detail="Configuração não encontrada")
    if not opcao["minimo"] <= entrada.valor <= opcao["maximo"]:
        raise HTTPException(status_code=422, detail=f"Use um valor de {opcao['minimo']} a {opcao['maximo']}")
    atual = db.get(Configuracao, chave)
    antes = atual.valor if atual else opcao["padrao"]
    if atual is None:
        atual = Configuracao(chave=chave)
        db.add(atual)
    atual.valor, atual.alterada_por, atual.alterada_em = entrada.valor, eu.nome, datetime.now(timezone.utc)
    acesso.auditar(db, eu, "configuracao_mudou", "configuracao", chave, de=antes, para=entrada.valor)
    db.commit()
    return configuracoes.todas(db)
