from sqlalchemy import and_, case, func, not_, or_, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql.elements import ColumnElement

from app.models.alerta import Alerta, AlertaMicrorregiao
from app.models.previsao import Acao


def _gravidade(acao) -> ColumnElement[int]:
    """evacuar = 3, preparar_saida = 2, atencao = 1 (alerta sem ação = 0)."""
    return case(
        (acao == Acao.evacuar, 3),
        (acao == Acao.preparar_saida, 2),
        (acao == Acao.atencao, 1),
        else_=0,
    )


def em_vigor() -> ColumnElement[bool]:
    """Não encerrado e sem expiração (ou expiração no futuro)."""
    return and_(
        Alerta.encerrado.is_(False),
        or_(Alerta.expira_em.is_(None), Alerta.expira_em > func.now()),
    )


def listar(
    db: Session, apenas_em_vigor: bool | None = None, microrregiao_id: int | None = None
) -> list[Alerta]:
    """Alertas por gravidade (evacuar > preparar_saida > atencao > sem ação) e depois
    do mais recente para o mais antigo. Com microrregiao_id, só os alertas que cobrem
    essa microrregião, ordenados pela ação nela."""
    gravidades = select(
        AlertaMicrorregiao.alerta_id,
        func.max(_gravidade(AlertaMicrorregiao.acao)).label("gravidade"),
    ).group_by(AlertaMicrorregiao.alerta_id)
    if microrregiao_id is not None:
        gravidades = gravidades.where(AlertaMicrorregiao.microrregiao_id == microrregiao_id)
    gravidades = gravidades.subquery()

    consulta = (
        select(Alerta)
        .outerjoin(gravidades, gravidades.c.alerta_id == Alerta.id)
        .options(selectinload(Alerta.microrregioes))
        .order_by(
            func.coalesce(gravidades.c.gravidade, 0).desc(),
            Alerta.publicado_em.desc(),
            Alerta.id.desc(),
        )
    )
    if microrregiao_id is not None:
        consulta = consulta.where(gravidades.c.alerta_id.is_not(None))
    if apenas_em_vigor is True:
        consulta = consulta.where(em_vigor())
    elif apenas_em_vigor is False:
        consulta = consulta.where(not_(em_vigor()))
    return list(db.scalars(consulta))


def buscar(db: Session, alerta_id: int) -> Alerta | None:
    consulta = (
        select(Alerta)
        .where(Alerta.id == alerta_id)
        .options(selectinload(Alerta.microrregioes))
    )
    return db.scalars(consulta).first()


def acao_mais_grave_em_vigor(db: Session, microrregiao_id: int) -> tuple[Acao, int] | None:
    """(ação, alerta_id) mais grave entre os alertas em vigor que cobrem a microrregião.
    Empate de gravidade: o alerta publicado mais recentemente."""
    consulta = (
        select(AlertaMicrorregiao.acao, Alerta.id)
        .join(Alerta, Alerta.id == AlertaMicrorregiao.alerta_id)
        .where(AlertaMicrorregiao.microrregiao_id == microrregiao_id, em_vigor())
        .order_by(
            _gravidade(AlertaMicrorregiao.acao).desc(),
            Alerta.publicado_em.desc(),
            Alerta.id.desc(),
        )
        .limit(1)
    )
    linha = db.execute(consulta).first()
    return (linha[0], linha[1]) if linha else None
