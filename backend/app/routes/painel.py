from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.repositories import leituras_repositories, mare_repositories
from app.schemas.painel import PainelResumo
from app.services import acesso
from app.services.painel import montar_resumo

router = APIRouter(tags=["painel"], dependencies=[Depends(acesso.consulta)])


@router.get("/painel/resumo", response_model=PainelResumo)
def resumo_do_painel(db: Session = Depends(get_db)):
    """Tudo o que a Visão geral do painel precisa, numa chamada.

    Os números vêm do painel.json e das previsões da execução mais recente com sucesso;
    `execucao` é a mais recente de todas (para mostrar se a última rodada deu erro).
    """
    ultima = mare_repositories.ultima_execucao(db)
    dados = mare_repositories.ultima_execucao(db, so_sucesso=True)
    painel = mare_repositories.painel(db, dados.id) if dados is not None else None
    if ultima is None or dados is None or not painel:
        raise HTTPException(status_code=404, detail="Nenhuma execução do modelo ainda")
    return montar_resumo(
        ultima,
        dados,
        painel,
        mare_repositories.previsoes_da_execucao(db, dados.id),
        leituras_repositories.ultima_compativel(db, dados.referencia),
    )
