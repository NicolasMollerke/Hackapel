from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, case, func, not_, or_, select, text, update
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql.elements import ColumnElement

from app.models.alerta import Alerta, AlertaMicrorregiao, OrigemAlerta, TipoAlerta
from app.models.microrregiao import Microrregiao
from app.models.agente import Agente
from app.models.previsao import Acao, Previsao, StatusPrevisao
from app.schemas.alerta import AlertaEntrada
from app.services.acesso import auditar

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


class JaPublicado(Exception):
    """O aviso já saiu: um rascunho publicado não muda nem se publica de novo."""


def _gravidade(acao) -> ColumnElement[int]:
    """evacuar = 3, preparar_saida = 2, atencao = 1 (alerta sem ação = 0)."""
    return case(
        (acao == Acao.evacuar, 3),
        (acao == Acao.preparar_saida, 2),
        (acao == Acao.atencao, 1),
        else_=0,
    )


def em_vigor() -> ColumnElement[bool]:
    """Publicado, não encerrado e sem expiração (ou expiração no futuro)."""
    return and_(
        Alerta.rascunho.is_(False),
        Alerta.encerrado.is_(False),
        or_(Alerta.expira_em.is_(None), Alerta.expira_em > func.now()),
    )


def listar(
    db: Session, apenas_em_vigor: bool | None = None, microrregiao_id: int | None = None,
    com_rascunhos: bool = False,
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
    if not com_rascunhos:
        consulta = consulta.where(Alerta.rascunho.is_(False))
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


def _preencher(db: Session, alerta: Alerta, entrada: AlertaEntrada, agente: Agente) -> None:
    """Confere a entrada e copia para o rascunho. Erros: MicrorregioesInexistentes, PrevisaoNaoValidada."""
    existentes = ids_existentes(db, entrada.microrregiao_ids)
    faltando = [i for i in entrada.microrregiao_ids if i not in existentes]
    if faltando:
        raise MicrorregioesInexistentes(faltando)
    if entrada.previsao_id is not None:
        previsao = db.get(Previsao, entrada.previsao_id)
        # "ajustada" é a original: quem vale é a versão derivada, que já nasce aprovada.
        if previsao is None or previsao.status != StatusPrevisao.aprovada:
            raise PrevisaoNaoValidada

    agora = datetime.now(timezone.utc)
    alerta.tipo = TIPO_POR_ACAO[entrada.acao]
    alerta.titulo, alerta.mensagem, alerta.orientacoes = entrada.titulo, entrada.mensagem, entrada.orientacoes
    alerta.origem = OrigemAlerta.previsao_aprovada if entrada.previsao_id else OrigemAlerta.defesa_civil
    alerta.previsao_id, alerta.justificativa = entrada.previsao_id, entrada.justificativa
    # No rascunho as duas datas só guardam a duração da vigência; publicar() refaz as duas.
    alerta.publicado_em = agora
    alerta.expira_em = agora + timedelta(hours=entrada.vigencia_horas) if entrada.vigencia_horas else None
    alerta.agente_id, alerta.autor_nome = agente.id, agente.nome
    alerta.microrregioes = [AlertaMicrorregiao(microrregiao_id=i, acao=entrada.acao) for i in entrada.microrregiao_ids]


def criar(db: Session, entrada: AlertaEntrada, agente: Agente) -> Alerta:
    """Grava um rascunho. Ele não aparece para a população até publicar()."""
    alerta = Alerta(rascunho=True, encerrado=False, abrigo_indicado=None)
    _preencher(db, alerta, entrada, agente)
    db.add(alerta)
    db.flush()
    auditar(db, agente, "aviso_rascunho", "alerta", alerta.id, titulo=alerta.titulo, previsao_id=alerta.previsao_id,
            justificativa=alerta.justificativa)
    db.commit()
    return alerta


def editar(db: Session, alerta: Alerta, entrada: AlertaEntrada, agente: Agente) -> None:
    if not alerta.rascunho:
        raise JaPublicado
    alerta.microrregioes.clear()
    db.flush()
    _preencher(db, alerta, entrada, agente)
    auditar(db, agente, "aviso_rascunho_editado", "alerta", alerta.id, titulo=alerta.titulo)
    db.commit()


def descartar(db: Session, alerta: Alerta, agente: Agente) -> None:
    if not alerta.rascunho:
        raise JaPublicado
    auditar(db, agente, "aviso_rascunho_descartado", "alerta", alerta.id, titulo=alerta.titulo)
    db.delete(alerta)
    db.commit()


def publicar(db: Session, alerta: Alerta, agente: Agente, envio: dict) -> None:
    """Confirma o rascunho: passa a aparecer no app. Condicional, para dois cliques não publicarem duas vezes."""
    if alerta.previsao_id is not None and db.get(Previsao, alerta.previsao_id).status != StatusPrevisao.aprovada:
        raise PrevisaoNaoValidada
    agora = datetime.now(timezone.utc)
    vigencia = alerta.expira_em - alerta.publicado_em if alerta.expira_em else None
    mudou = db.execute(
        update(Alerta).where(Alerta.id == alerta.id, Alerta.rascunho.is_(True))
        .values(rascunho=False, publicado_em=agora, expira_em=agora + vigencia if vigencia else None, envio=envio)
        .execution_options(synchronize_session=False)
    ).rowcount
    if mudou != 1:
        db.rollback()
        raise JaPublicado
    auditar(db, agente, "aviso_publicado", "alerta", alerta.id, titulo=alerta.titulo, envio=envio)
    db.commit()
    db.refresh(alerta)


def encerrar(db: Session, alerta: Alerta, agente: Agente) -> None:
    """Tira o alerta do app. Erro: JaEncerrado."""
    if alerta.encerrado:
        raise JaEncerrado
    # Condicional: dois cliques (ou duas pessoas) ao mesmo tempo, só um encerra.
    mudou = db.execute(
        update(Alerta).where(Alerta.id == alerta.id, Alerta.encerrado.is_(False))
        .values(encerrado=True, encerrado_em=datetime.now(timezone.utc), encerrado_por=agente.nome)
        .execution_options(synchronize_session=False)
    ).rowcount
    if mudou != 1:
        db.rollback()
        raise JaEncerrado
    auditar(db, agente, "aviso_encerrado", "alerta", alerta.id, titulo=alerta.titulo)
    db.commit()
    db.refresh(alerta)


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
    if db.get_bind().dialect.name == "sqlite":
        from app.config.sqlite_geo import areas_sugeridas as em_python

        return em_python(db, previsao_id, AREA_MINIMA_SUGESTAO_M2)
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
