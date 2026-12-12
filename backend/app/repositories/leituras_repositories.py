from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.leitura import EstacaoNivel, LeituraNivel


def ultima(db: Session, estacao: EstacaoNivel) -> LeituraNivel | None:
    """Leitura mais recente da estação (usa o índice estacao + medido_em)."""
    consulta = (
        select(LeituraNivel)
        .where(LeituraNivel.estacao == estacao)
        .order_by(LeituraNivel.medido_em.desc())
        .limit(1)
    )
    return db.scalars(consulta).first()


def criar(
    db: Session, estacao: EstacaoNivel, nivel_m, fonte: str, medido_em=None, observacao: str | None = None
) -> LeituraNivel:
    """Grava uma leitura (medido_em padrão: agora)."""
    from datetime import datetime, timezone

    leitura = LeituraNivel(
        estacao=estacao,
        nivel_m=nivel_m,
        fonte=fonte,
        observacao=observacao or None,
        medido_em=medido_em or datetime.now(timezone.utc),
    )
    db.add(leitura)
    db.commit()
    db.refresh(leitura)
    return leitura


def historico(db: Session, estacao: EstacaoNivel, desde: datetime) -> list[LeituraNivel]:
    """Leituras da estação a partir de `desde`, da mais antiga para a mais recente."""
    consulta = (
        select(LeituraNivel)
        .where(LeituraNivel.estacao == estacao, LeituraNivel.medido_em >= desde)
        .order_by(LeituraNivel.medido_em, LeituraNivel.id)
    )
    return list(db.scalars(consulta))
