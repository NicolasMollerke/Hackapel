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
