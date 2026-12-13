"""Quem é o agente e o que ele pode fazer. A autorização é sempre da API, nunca só da tela."""

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Header, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.agente import Agente, EventoAuditoria, Perfil, SessaoAgente
from app.services import limite

DURACAO_SESSAO = timedelta(hours=12)
ORDEM = list(Perfil)  # consulta < revisao < publicacao < administracao
MAX_FALHAS, JANELA_S = 5, 60  # por usuário
FALHAS_IP = limite.Regra(30, 600)  # por IP, para quem troca de usuário a cada tentativa
_falhas = limite.Contador()  # memória limitada: nomes inventados não enchem o servidor


def modo_demo() -> bool:
    """Ligado só pelo start-local.sh. Mostra os usuários de teste na tela de entrada."""
    return os.getenv("MODO_DEMO") == "1"


# Só existem no banco de demonstração (scripts/preparar_demo.py), que nunca é o de produção.
AGENTES_DEMO = [
    {"usuario": "consulta", "nome": "Agente de consulta (demo)", "perfil": "consulta", "senha": "demo"},
    {"usuario": "revisao", "nome": "Agente de revisão (demo)", "perfil": "revisao", "senha": "demo"},
    {"usuario": "publicacao", "nome": "Agente de publicação (demo)", "perfil": "publicacao", "senha": "demo"},
    {"usuario": "admin", "nome": "Administração (demo)", "perfil": "administracao", "senha": "demo"},
]


def _scrypt(senha: str, sal: bytes) -> bytes:
    return hashlib.scrypt(senha.encode(), salt=sal, n=2**14, r=8, p=1, dklen=32)


def gerar_hash(senha: str) -> str:
    sal = secrets.token_bytes(16)
    return f"{sal.hex()}${_scrypt(senha, sal).hex()}"


def conferir(senha: str, guardado: str) -> bool:
    sal, resumo = guardado.split("$")
    return hmac.compare_digest(_scrypt(senha, bytes.fromhex(sal)).hex(), resumo)


def _resumo(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


_HASH_FALSO = gerar_hash(secrets.token_hex(8))


def entrar(db: Session, usuario: str, senha: str, ip: str = "desconhecido") -> tuple[str, Agente, datetime]:
    regras = ((f"usuario:{usuario}", limite.Regra(MAX_FALHAS, JANELA_S)), (f"ip:{ip}", FALHAS_IP))
    for chave, regra in regras:
        if espera := _falhas.ver(chave, regra):
            raise HTTPException(429, "Muitas tentativas. Espere um pouco e tente de novo",
                                headers={"Retry-After": str(espera)})
    agente = db.scalars(select(Agente).where(Agente.usuario == usuario, Agente.ativo)).first()
    # Confere sempre, para o tempo de resposta não dizer se o usuário existe.
    if not conferir(senha, agente.senha_hash if agente else _HASH_FALSO) or agente is None:
        for chave, regra in regras:
            _falhas.registrar(chave, regra)
        raise HTTPException(401, "Usuário ou senha incorretos")
    _falhas.esquecer(regras[0][0])
    token, expira = secrets.token_urlsafe(32), datetime.now(timezone.utc) + DURACAO_SESSAO
    db.execute(delete(SessaoAgente).where(SessaoAgente.expira_em < datetime.now(timezone.utc)))
    db.add(SessaoAgente(token_hash=_resumo(token), agente_id=agente.id, expira_em=expira))
    db.commit()
    return token, agente, expira


def sair(db: Session, token: str) -> None:
    db.execute(delete(SessaoAgente).where(SessaoAgente.token_hash == _resumo(token)))
    db.commit()


def token_do_cabecalho(authorization: str | None = Header(None)) -> str | None:
    tipo, _, token = (authorization or "").partition(" ")
    return token if tipo.lower() == "bearer" and token else None


def agente_opcional(
    token: str | None = Depends(token_do_cabecalho), db: Session = Depends(get_db)
) -> Agente | None:
    if token is None:
        return None
    sessao = db.get(SessaoAgente, _resumo(token))
    if sessao is None or sessao.expira_em <= datetime.now(timezone.utc) or not sessao.agente.ativo:
        raise HTTPException(401, "Sessão encerrada. Entre de novo")
    return sessao.agente


def agente_atual(agente: Agente | None = Depends(agente_opcional)) -> Agente:
    if agente is None:
        raise HTTPException(401, "Entre na central para continuar")
    return agente


def exigir(minimo: Perfil):
    """Dependência: agente com este perfil ou um maior."""

    def dependencia(agente: Agente = Depends(agente_atual)) -> Agente:
        if ORDEM.index(agente.perfil) < ORDEM.index(minimo):
            raise HTTPException(403, f"Seu perfil ({agente.perfil.value}) não permite esta ação")
        return agente

    return dependencia


consulta = exigir(Perfil.consulta)
revisao = exigir(Perfil.revisao)
publicacao = exigir(Perfil.publicacao)
administracao = exigir(Perfil.administracao)


def auditar(db: Session, agente: Agente | None, acao: str, entidade: str, entidade_id=None, **detalhes) -> None:
    """Acrescenta um evento na transação em curso (sem commit): ou grava junto com a mudança, ou nada."""
    db.add(EventoAuditoria(
        agente_id=agente.id if agente else None, agente_nome=agente.nome if agente else "sistema",
        acao=acao, entidade=entidade, entidade_id=None if entidade_id is None else str(entidade_id),
        detalhes=detalhes or None,
    ))
