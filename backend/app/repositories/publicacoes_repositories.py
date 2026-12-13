"""Publicação do mapa: só o que a Defesa Civil liberou, com validade, e uma por vez."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.agente import Agente
from app.models.alerta import Alerta
from app.models.previsao import Previsao, StatusPrevisao
from app.models.publicacao import Publicacao
from app.services.acesso import auditar


class NaoPublicavel(Exception):
    """A previsão não pode ir para a população (a mensagem diz por quê)."""


class PrevisaoAntiga(NaoPublicavel):
    """O horário previsto já passou há mais de um dia: exige confirmação explícita."""


def vigente(db: Session) -> Publicacao | None:
    return db.scalars(
        select(Publicacao).where(Publicacao.estado == "publicada", Publicacao.valida_ate > datetime.now(timezone.utc))
    ).first()


def ultima(db: Session) -> Publicacao | None:
    return db.scalars(select(Publicacao).order_by(Publicacao.publicada_em.desc(), Publicacao.id.desc()).limit(1)).first()


def listar(db: Session, limite: int = 50) -> list[Publicacao]:
    return list(db.scalars(select(Publicacao).order_by(Publicacao.publicada_em.desc(), Publicacao.id.desc()).limit(limite)))


def _encerrar(p: Publicacao, estado: str, quem: str, motivo: str) -> None:
    p.estado, p.encerrada_em, p.encerrada_por, p.motivo_encerramento = estado, datetime.now(timezone.utc), quem, motivo


def publicar(db: Session, previsao: Previsao, agente: Agente, justificativa: str, validade_horas: int,
             aceitar_antiga: bool = False) -> Publicacao:
    if previsao.status != StatusPrevisao.aprovada:
        raise NaoPublicavel("Só uma previsão aprovada pode ser publicada. Aprovar outra da mesma rodada não libera esta")
    if previsao.cenario == "G":
        raise NaoPublicavel("O cenário G é uma faixa, sem mapa próprio")
    agora = datetime.now(timezone.utc)
    if previsao.alvo_em and previsao.alvo_em + timedelta(hours=24) < agora and not aceitar_antiga:
        raise PrevisaoAntiga("O horário previsto já passou há mais de 24 h. Confirme que quer publicar mesmo assim")
    atual = db.scalars(select(Publicacao).where(Publicacao.estado == "publicada").with_for_update()).first()
    if atual is not None:
        if atual.previsao_id == previsao.id and atual.valida_ate > agora:
            raise NaoPublicavel("Esta previsão já está publicada")
        _encerrar(atual, "substituida", agente.nome, f"Substituída pela previsão #{previsao.id}")
        db.flush()
    nova = Publicacao(previsao_id=previsao.id, estado="publicada", justificativa=justificativa, agente_id=agente.id,
                      agente_nome=agente.nome, publicada_em=agora, valida_ate=agora + timedelta(hours=validade_horas))
    db.add(nova)
    try:
        db.flush()
    except IntegrityError as erro:  # duas pessoas publicando ao mesmo tempo (índice único)
        db.rollback()
        raise NaoPublicavel("Outra publicação acabou de ser feita. Atualize a tela") from erro
    auditar(db, agente, "mapa_publicado", "publicacao", nova.id, previsao_id=previsao.id, cenario=previsao.cenario,
            horizonte_horas=previsao.horizonte_horas, validade_horas=validade_horas, justificativa=justificativa)
    db.commit()
    return nova


def retirar(db: Session, publicacao: Publicacao, agente: Agente, motivo: str, encerrar_avisos: bool) -> int:
    """Tira o mapa do app. Devolve quantos avisos ligados à previsão foram encerrados junto."""
    if publicacao.estado != "publicada":
        raise NaoPublicavel("Esta publicação já não está no ar")
    # Condicional: duas pessoas retirando ao mesmo tempo, só uma grava (e só um evento no histórico).
    mudou = db.execute(
        update(Publicacao).where(Publicacao.id == publicacao.id, Publicacao.estado == "publicada")
        .values(estado="retirada", encerrada_em=datetime.now(timezone.utc), encerrada_por=agente.nome,
                motivo_encerramento=motivo).execution_options(synchronize_session=False)
    ).rowcount
    if mudou != 1:
        db.rollback()
        raise NaoPublicavel("Esta publicação já não está no ar")
    avisos = 0
    if encerrar_avisos:
        avisos = db.execute(
            update(Alerta)
            .where(Alerta.previsao_id == publicacao.previsao_id, Alerta.encerrado.is_(False), Alerta.rascunho.is_(False))
            .values(encerrado=True, encerrado_em=datetime.now(timezone.utc), encerrado_por=agente.nome)
        ).rowcount
    auditar(db, agente, "mapa_retirado", "publicacao", publicacao.id, motivo=motivo, avisos_encerrados=avisos)
    db.commit()
    db.refresh(publicacao)
    return avisos
