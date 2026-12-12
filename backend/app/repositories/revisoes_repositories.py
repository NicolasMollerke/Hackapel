from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.previsao import Previsao, StatusPrevisao
from app.models.revisao import DecisaoRevisao, Revisao
from app.schemas.revisao import RevisaoEntrada

DECISAO_PARA_STATUS = {
    DecisaoRevisao.aprovar: StatusPrevisao.aprovada,
    DecisaoRevisao.ajustar: StatusPrevisao.ajustada,
    DecisaoRevisao.rejeitar: StatusPrevisao.rejeitada,
}


class JaRevisada(Exception):
    pass


def revisar(db: Session, previsao: Previsao, entrada: RevisaoEntrada) -> Revisao:
    """Grava a revisão e muda o status da previsão, na mesma transação.

    Só esta previsão muda: as do mesmo horizonte no outro cenário são revisadas à parte.
    """
    if previsao.status != StatusPrevisao.pendente:
        raise JaRevisada
    revisao = Revisao(previsao_id=previsao.id, **entrada.model_dump())
    previsao.status = DECISAO_PARA_STATUS[entrada.decisao]
    db.add(revisao)
    try:
        db.commit()
    except IntegrityError as erro:  # outra revisão gravada ao mesmo tempo (índice único)
        db.rollback()
        raise JaRevisada from erro
    db.refresh(revisao)
    return revisao
