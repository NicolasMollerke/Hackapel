from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.agente import Agente
from app.repositories.mare_repositories import VERSAO_EXIBIDA
from app.schemas.central import AgenteSaida, LoginEntrada, SessaoSaida
from app.services import acesso, limite

router = APIRouter(tags=["acesso"])


@router.get("/sistema")
def sistema():
    """Se é demonstração local, a tela de entrada mostra os usuários de teste."""
    demo = acesso.modo_demo()
    return {"demo": demo, "versao_exibida": VERSAO_EXIBIDA, "envio": "simulado",
            "agentes_demo": acesso.AGENTES_DEMO if demo else []}


@router.post("/sessao", response_model=SessaoSaida, status_code=201)
def entrar(entrada: LoginEntrada, request: Request, db: Session = Depends(get_db)):
    token, agente, expira = acesso.entrar(db, entrada.usuario.strip().lower(), entrada.senha, limite.ip(request))
    return {"token": token, "expira_em": expira, "agente": agente}


@router.get("/sessao", response_model=AgenteSaida)
def quem_sou(agente: Agente = Depends(acesso.agente_atual)):
    return agente


@router.delete("/sessao", status_code=204)
def sair(
    token: str | None = Depends(acesso.token_do_cabecalho), db: Session = Depends(get_db),
    _: Agente = Depends(acesso.agente_atual),
):
    acesso.sair(db, token)
