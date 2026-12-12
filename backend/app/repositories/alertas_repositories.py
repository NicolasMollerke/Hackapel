from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, case, func, not_, or_, select, text
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql.elements import ColumnElement

from app.models.alerta import Alerta, AlertaMicrorregiao, OrigemAlerta, TipoAlerta
from app.models.microrregiao import Microrregiao
from app.models.previsao import Acao, Previsao, StatusPrevisao
from app.schemas.alerta import AlertaEntrada

# Tipo do alerta (ícone e rótulo no app) a partir do nível escolhido no painel.
TIPO_POR_ACAO = {
    Acao.evacuar: TipoAlerta.evacuacao,
    Acao.preparar_saida: TipoAlerta.alerta_cheia,
    Acao.atencao: TipoAlerta.alerta_cheia,
}

# Abaixo disso a mancha só encosta na microrregião (borda, ruído da geometria).
AREA_MINIMA_SUGESTAO_M2 = 2000


class MicrorregioesInexistentes(Exception):
    def __init__(self, ids: list[int]):
        super().__init__(ids)
        self.ids = ids


class PrevisaoNaoValidada(Exception):
    pass


class JaEncerrado(Exception):
    pass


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


def ids_existentes(db: Session, ids: list[int]) -> set[int]:
    return set(db.scalars(select(Microrregiao.id).where(Microrregiao.id.in_(ids))))


def criar(db: Session, entrada: AlertaEntrada) -> Alerta:
    """Grava o alerta já em vigor. Erros: MicrorregioesInexistentes, PrevisaoNaoValidada."""
    existentes = ids_existentes(db, entrada.microrregiao_ids)
    faltando = [i for i in entrada.microrregiao_ids if i not in existentes]
    if faltando:
        raise MicrorregioesInexistentes(faltando)

    if entrada.previsao_id is not None:
        previsao = db.get(Previsao, entrada.previsao_id)
        if previsao is None or previsao.status not in (StatusPrevisao.aprovada, StatusPrevisao.ajustada):
            raise PrevisaoNaoValidada

    agora = datetime.now(timezone.utc)
    alerta = Alerta(
        tipo=TIPO_POR_ACAO[entrada.acao],
        titulo=entrada.titulo,
        mensagem=entrada.mensagem,
        orientacoes=entrada.orientacoes,
        abrigo_indicado=None,
        origem=OrigemAlerta.previsao_aprovada if entrada.previsao_id else OrigemAlerta.defesa_civil,
        previsao_id=entrada.previsao_id,
        publicado_em=agora,
        expira_em=agora + timedelta(hours=entrada.vigencia_horas) if entrada.vigencia_horas else None,
        encerrado=False,
        microrregioes=[
            AlertaMicrorregiao(microrregiao_id=i, acao=entrada.acao) for i in entrada.microrregiao_ids
        ],
    )
    db.add(alerta)
    db.commit()
    return alerta


def encerrar(db: Session, alerta: Alerta) -> None:
    """Tira o alerta do app. Erro: JaEncerrado."""
    if alerta.encerrado:
        raise JaEncerrado
    alerta.encerrado = True
    db.commit()


# Manchas do MARÉ (previsoes_manchas) ou áreas das demais previsões (previsoes_areas).
_SQL_AREAS_SUGERIDAS = text("""
WITH areas AS (
    SELECT m.acao, m.geom
    FROM manchas m
    JOIN previsoes_manchas pm ON pm.mancha_id = m.id
    WHERE pm.previsao_id = :previsao_id
    UNION ALL
    SELECT a.acao, a.geom
    FROM previsoes_areas a
    WHERE a.previsao_id = :previsao_id
),
-- Área de cada ação dentro de cada microrregião; descarta os toques de borda.
cruzamentos AS (
    SELECT mr.id, mr.codigo, mr.nome, mr.macrorregiao, a.acao::text AS acao,
           SUM(ST_Area(ST_Intersection(mr.geom, a.geom)::geography)) AS area_m2
    FROM microrregioes mr
    JOIN areas a ON ST_Intersects(mr.geom, a.geom)
    GROUP BY mr.id, mr.codigo, mr.nome, mr.macrorregiao, a.acao
    HAVING SUM(ST_Area(ST_Intersection(mr.geom, a.geom)::geography)) >= :area_minima
)
SELECT id, codigo, nome, macrorregiao,
       MAX(CASE acao WHEN 'evacuar' THEN 3 WHEN 'preparar_saida' THEN 2 ELSE 1 END) AS gravidade,
       SUM(area_m2) AS area_m2
FROM cruzamentos
GROUP BY id, codigo, nome, macrorregiao
ORDER BY gravidade DESC, area_m2 DESC
""")


_ACAO_POR_GRAVIDADE = {3: Acao.evacuar, 2: Acao.preparar_saida, 1: Acao.atencao}


def areas_sugeridas(db: Session, previsao_id: int) -> list[dict]:
    """Microrregiões atingidas pela mancha da previsão, da mais grave para a menos grave."""
    linhas = db.execute(
        _SQL_AREAS_SUGERIDAS, {"previsao_id": previsao_id, "area_minima": AREA_MINIMA_SUGESTAO_M2}
    ).all()
    return [
        {
            "id": l.id,
            "codigo": l.codigo,
            "nome": l.nome,
            "macrorregiao": l.macrorregiao,
            "acao": _ACAO_POR_GRAVIDADE[l.gravidade],
            "area_atingida_m2": round(l.area_m2),
        }
        for l in linhas
    ]
