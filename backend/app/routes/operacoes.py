"""Operações: ocorrências e SOS, abrigos, estoque, voluntários e transportes.

/publico/* é do app, sem sessão. O resto exige sessão na central. Contatos só saem para quem tem
perfil de revisão ou maior.
"""

import os
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query, Request, Response
from pydantic import AwareDatetime, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.agente import Agente, Perfil
from app.models.operacoes import Abrigo, ItemEstoque, MovimentoEstoque, Ocorrencia, Transporte, Voluntario
from app.repositories import operacoes_repositories as repo
from app.schemas import operacoes as s
from app.services import acesso, limite, triagem

publico = APIRouter(prefix="/publico", tags=["público"], dependencies=[Depends(limite.consulta_publica)])
router = APIRouter(tags=["operações"], dependencies=[Depends(acesso.consulta)])


def recepcao_ligada() -> bool:
    """Sem ninguém de plantão lendo, receber um SOS seria pior que recusar: em produção vem desligado."""
    return acesso.modo_demo() or os.getenv("RECEBER_OCORRENCIAS") == "1"


def _buscar(modelo, nome: str, feminino: bool = False):
    def dependencia(item_id: int, db: Session = Depends(get_db)):
        objeto = db.get(modelo, item_id)
        if objeto is None:
            raise HTTPException(status_code=404, detail=f"{nome} não encontrad{'a' if feminino else 'o'}")
        return objeto

    return dependencia


def _regra(funcao, *args, **kwargs):
    try:
        return funcao(*args, **kwargs)
    except repo.VersaoAntiga as erro:
        raise HTTPException(status_code=412, detail=str(erro)) from erro
    except repo.ForaDaRegiao as erro:
        raise HTTPException(status_code=422, detail=str(erro)) from erro
    except repo.Recusado as erro:
        raise HTTPException(status_code=409, detail=str(erro)) from erro


def _versao(if_match: str | None) -> datetime | None:
    """If-Match com o `atualizado_em` que a tela mostrava (ISO). Sem ele, grava como antes."""
    if not if_match:
        return None
    try:
        return datetime.fromisoformat(if_match.strip().strip('"').replace("Z", "+00:00"))
    except ValueError as erro:
        raise HTTPException(status_code=422, detail="If-Match deve ser o atualizado_em do abrigo") from erro


def _sem_contato(agente: Agente, saida):
    """Perfil de consulta vê que existe um contato, mas não qual é."""
    if agente.perfil == Perfil.consulta and saida.contato:
        saida.contato = "oculto para o perfil de consulta"
    return saida


# ---- Público


@publico.post("/ocorrencias", response_model=s.OcorrenciaPublica, status_code=201)
def enviar_ocorrencia(
    entrada: s.OcorrenciaEntrada, request: Request, resposta: Response, db: Session = Depends(get_db)
):
    """Recebe do app. Idempotente pela `chave_cliente`: reenviar devolve 200 com o mesmo registro.

    SOS do mesmo aparelho com um pedido aberto vira toque nesse pedido (200). Passou do limite: relato recebe
    429 e fica na fila do app; SOS é gravado assim mesmo, marcado, e a resposta é 429 com o recibo e Retry-After.
    """
    if not recepcao_ligada():
        raise HTTPException(status_code=503, detail="Este servidor não está recebendo pedidos. Ligue 199 ou 193")
    espera = limite.envio_publico(request, entrada.aparelho)
    if espera and entrada.tipo not in triagem.URGENTES:
        raise limite.recusar(espera, "Muitos envios seguidos deste aparelho ou rede. O app tenta de novo sozinho")
    try:
        o, nova = repo.receber(db, entrada, "app", acima_do_limite=bool(espera))
    except repo.ForaDaRegiao as erro:
        raise HTTPException(status_code=422, detail=str(erro)) from erro
    if espera:
        resposta.status_code = 429
        resposta.headers["Retry-After"] = str(espera)
    elif not nova:
        resposta.status_code = 200
    return _recibo(o, entrada.chave_cliente)


@publico.get("/ocorrencias/{chave}", response_model=s.OcorrenciaPublica)
def acompanhar_ocorrencia(chave: str = Path(max_length=64), db: Session = Depends(get_db)):
    """Situação do pedido, só para quem tem uma das chaves geradas no aparelho que enviou."""
    achado = repo.por_chave(db, chave)
    if achado is None:
        raise HTTPException(status_code=404, detail="Pedido não encontrado")
    return _recibo(achado[0], chave)


def _recibo(o: Ocorrencia, chave: str) -> dict:
    return {"chave_cliente": chave, "protocolo": o.id, "situacao": o.situacao, "recebida_em": o.recebida_em,
            "toques": o.toques or 1}


@publico.get("/abrigos", response_model=list[s.AbrigoPublico])
def abrigos_abertos(db: Session = Depends(get_db)):
    abertos = db.scalars(select(Abrigo).where(Abrigo.situacao == "aberto").order_by(Abrigo.nome)).all()
    return [_abrigo(a) for a in abertos]


def _abrigo(a: Abrigo, **extra) -> dict:
    return {**{c.name: getattr(a, c.name) for c in Abrigo.__table__.columns}, "vagas": a.capacidade - a.ocupacao, **extra}


# ---- Ocorrências


@router.get("/operacoes/resumo", response_model=s.ResumoOperacoes)
def resumo(db: Session = Depends(get_db)):
    return repo.resumo(db)


@router.get("/ocorrencias", response_model=list[s.OcorrenciaSaida])
def listar_ocorrencias(
    abertas: bool | None = None, limite: int = Query(500, ge=1, le=2000), db: Session = Depends(get_db),
    agente: Agente = Depends(acesso.consulta),
):
    """Abertas primeiro, da mais urgente para a menos urgente e depois por ordem de chegada."""
    linhas = repo.listar_ocorrencias(db, abertas, limite)
    saida = []
    for o in linhas:
        x = s.OcorrenciaSaida.model_validate(o)
        x.proximas = repo.proximas(o, linhas) if o.situacao in repo.ABERTAS else []
        saida.append(_sem_contato(agente, x))
    return saida


class OcorrenciaDaCentral(s.OcorrenciaEntrada):
    """Registro feito por um agente (telefone, rádio)."""

    chave_cliente: str = Field(default_factory=lambda: str(uuid.uuid4()), min_length=16, max_length=64)
    criada_em: AwareDatetime = Field(default_factory=lambda: datetime.now(timezone.utc))


@router.post("/ocorrencias", response_model=s.OcorrenciaSaida, status_code=201)
def registrar_ocorrencia(
    entrada: OcorrenciaDaCentral, db: Session = Depends(get_db), agente: Agente = Depends(acesso.revisao)
):
    return repo.receber(db, entrada, "central", agente)[0]


@router.patch("/ocorrencias/{item_id}", response_model=s.OcorrenciaSaida)
def mudar_ocorrencia(
    mudanca: s.OcorrenciaMudanca, o: Ocorrencia = Depends(_buscar(Ocorrencia, "Ocorrência", True)),
    db: Session = Depends(get_db), agente: Agente = Depends(acesso.revisao),
):
    """Triagem, responsável e situação. O que a pessoa enviou nunca muda."""
    return _regra(repo.mudar_ocorrencia, db, o, mudanca, agente)


@router.get("/agentes/responsaveis")
def responsaveis(db: Session = Depends(get_db)):
    agentes = db.scalars(select(Agente).where(Agente.ativo, Agente.perfil != Perfil.consulta).order_by(Agente.nome))
    return [{"id": a.id, "nome": a.nome} for a in agentes]


# ---- Abrigos


def _saida_abrigos(db: Session, abrigos: list[Abrigo], agente: Agente) -> list[s.AbrigoSaida]:
    expostos = repo.exposicoes(db, abrigos)
    return [_sem_contato(agente, s.AbrigoSaida(**_abrigo(a, exposicao=expostos.get(a.id)))) for a in abrigos]


@router.get("/abrigos", response_model=list[s.AbrigoSaida])
def listar_abrigos(db: Session = Depends(get_db), agente: Agente = Depends(acesso.consulta)):
    return _saida_abrigos(db, list(db.scalars(select(Abrigo).order_by(Abrigo.nome))), agente)


@router.post("/abrigos", response_model=s.AbrigoSaida, status_code=201)
def criar_abrigo(entrada: s.AbrigoEntrada, db: Session = Depends(get_db), agente: Agente = Depends(acesso.revisao)):
    return _saida_abrigos(db, [_regra(repo.salvar_abrigo, db, None, entrada, agente)], agente)[0]


@router.put("/abrigos/{item_id}", response_model=s.AbrigoSaida)
def editar_abrigo(
    entrada: s.AbrigoEntrada, abrigo: Abrigo = Depends(_buscar(Abrigo, "Abrigo")), db: Session = Depends(get_db),
    agente: Agente = Depends(acesso.revisao), if_match: str | None = Header(None),
):
    """Com If-Match (o `atualizado_em` que a tela mostrava), recusa com 412 se outra pessoa mudou o abrigo."""
    return _saida_abrigos(db, [_regra(repo.salvar_abrigo, db, abrigo, entrada, agente, versao=_versao(if_match))], agente)[0]


@router.post("/abrigos/{item_id}/ocupacao", response_model=s.AbrigoSaida)
def registrar_ocupacao(
    entrada: s.OcupacaoEntrada, abrigo: Abrigo = Depends(_buscar(Abrigo, "Abrigo")), db: Session = Depends(get_db),
    agente: Agente = Depends(acesso.revisao),
):
    """Entrada (+) ou saída (−) de pessoas. Nunca passa da capacidade nem fica negativa."""
    return _saida_abrigos(db, [_regra(repo.ocupacao, db, abrigo, entrada, agente)], agente)[0]


# ---- Estoque


@router.get("/estoque", response_model=list[s.ItemSaida])
def listar_estoque(db: Session = Depends(get_db)):
    return db.scalars(select(ItemEstoque).order_by(ItemEstoque.abrigo_id, ItemEstoque.nome)).all()


@router.post("/estoque", response_model=s.ItemSaida, status_code=201)
def criar_item(entrada: s.ItemEntrada, db: Session = Depends(get_db), agente: Agente = Depends(acesso.revisao)):
    return _regra(repo.criar_item, db, entrada, agente)


@router.post("/estoque/{item_id}/movimentos", response_model=s.MovimentoSaida, status_code=201)
def movimentar(
    entrada: s.MovimentoEntrada, item: ItemEstoque = Depends(_buscar(ItemEstoque, "Item")),
    db: Session = Depends(get_db), agente: Agente = Depends(acesso.revisao),
):
    return _regra(repo.movimentar, db, item, entrada, agente)


@router.get("/estoque/movimentos", response_model=list[s.MovimentoSaida])
def listar_movimentos(limite: int = Query(500, ge=1, le=5000), db: Session = Depends(get_db)):
    return db.scalars(select(MovimentoEstoque).order_by(MovimentoEstoque.id.desc()).limit(limite)).all()


# ---- Voluntários


@router.get("/voluntarios", response_model=list[s.VoluntarioSaida])
def listar_voluntarios(db: Session = Depends(get_db), agente: Agente = Depends(acesso.consulta)):
    return [_sem_contato(agente, s.VoluntarioSaida.model_validate(v))
            for v in db.scalars(select(Voluntario).order_by(Voluntario.nome))]


def _salvar_voluntario(db: Session, v: Voluntario, entrada: s.VoluntarioEntrada, agente: Agente, acao: str) -> Voluntario:
    if entrada.abrigo_id and db.get(Abrigo, entrada.abrigo_id) is None:
        raise HTTPException(status_code=422, detail="Abrigo não encontrado")
    for campo, valor in entrada.model_dump().items():
        setattr(v, campo, valor)
    db.add(v)
    db.flush()
    acesso.auditar(db, agente, acao, "voluntario", v.id, disponivel=v.disponivel, abrigo_id=v.abrigo_id)
    db.commit()
    return v


@router.post("/voluntarios", response_model=s.VoluntarioSaida, status_code=201)
def criar_voluntario(entrada: s.VoluntarioEntrada, db: Session = Depends(get_db), agente: Agente = Depends(acesso.revisao)):
    return _salvar_voluntario(db, Voluntario(), entrada, agente, "voluntario_criado")


@router.put("/voluntarios/{item_id}", response_model=s.VoluntarioSaida)
def editar_voluntario(
    entrada: s.VoluntarioEntrada, v: Voluntario = Depends(_buscar(Voluntario, "Cadastro")),
    db: Session = Depends(get_db), agente: Agente = Depends(acesso.revisao),
):
    return _salvar_voluntario(db, v, entrada, agente, "voluntario_editado")


# ---- Transportes


@router.get("/transportes", response_model=list[s.TransporteSaida])
def listar_transportes(limite: int = Query(300, ge=1, le=2000), db: Session = Depends(get_db)):
    return db.scalars(select(Transporte).order_by(Transporte.id.desc()).limit(limite)).all()


@router.post("/transportes", response_model=s.TransporteSaida, status_code=201)
def pedir_transporte(entrada: s.TransporteEntrada, db: Session = Depends(get_db), agente: Agente = Depends(acesso.revisao)):
    return _regra(repo.pedir_transporte, db, entrada, agente)


@router.patch("/transportes/{item_id}", response_model=s.TransporteSaida)
def mudar_transporte(
    mudanca: s.TransporteMudanca, t: Transporte = Depends(_buscar(Transporte, "Transporte")),
    db: Session = Depends(get_db), agente: Agente = Depends(acesso.revisao),
):
    """Ao concluir, as pessoas entram na ocupação do abrigo de destino."""
    return _regra(repo.mudar_transporte, db, t, mudanca, agente)
