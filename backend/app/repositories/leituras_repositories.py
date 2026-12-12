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


def criar(db: Session, estacao: EstacaoNivel, nivel_m, fonte: str, medido_em=None) -> LeituraNivel:
    """Grava uma leitura (medido_em padrão: agora)."""
    from datetime import datetime, timezone

    leitura = LeituraNivel(
        estacao=estacao,
        nivel_m=nivel_m,
        fonte=fonte,
        medido_em=medido_em or datetime.now(timezone.utc),
    )
    db.add(leitura)
    db.commit()
    db.refresh(leitura)
    return leitura
