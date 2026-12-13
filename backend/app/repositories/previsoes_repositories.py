import json

from sqlalchemy import func, literal, select
from sqlalchemy.orm import Session

from app.models.execucao import ExecucaoModelo
from app.models.mare import Mancha, previsoes_manchas
from app.models.previsao import Acao, CenarioDique, OrigemPrevisao, Previsao, PrevisaoArea, StatusPrevisao
from app.repositories.mare_repositories import da_versao_exibida
from app.schemas.previsao import PrevisaoEntrada  # noqa: F401  (usado no POST, mais tarde)


def listar(
    db: Session,
    status: StatusPrevisao | None = None,
    origem: OrigemPrevisao | None = None,
    cenario_dique: CenarioDique | None = None,
    horizonte_dias: int | None = None,
) -> list[Previsao]:
    consulta = select(Previsao).order_by(Previsao.criada_em.desc(), Previsao.id)
    if status is not None:
        consulta = consulta.where(Previsao.status == status)
    if origem is not None:
        consulta = consulta.where(Previsao.origem == origem)
    if cenario_dique is not None:
        consulta = consulta.where(Previsao.cenario_dique == cenario_dique)
    if horizonte_dias is not None:
        consulta = consulta.where(Previsao.horizonte_dias == horizonte_dias)
    return list(db.scalars(consulta))


def buscar(db: Session, previsao_id: int) -> Previsao | None:
    return db.get(Previsao, previsao_id)


def _feature(area_id: int, previsao_id: int, acao: Acao, geom_geojson: str) -> dict:
    return {
        "type": "Feature",
        "id": area_id,
        "properties": {"area_id": area_id, "previsao_id": previsao_id, "acao": acao.value},
        "geometry": json.loads(geom_geojson),
    }


def _areas_das_manchas(db: Session, previsao_id: int, acao: Acao | None) -> list:
    """Previsões do MARÉ: as áreas são as manchas ligadas em previsoes_manchas."""
    consulta = (
        select(Mancha.id, literal(previsao_id), Mancha.acao, func.ST_AsGeoJSON(Mancha.geom, 6))
        .join(previsoes_manchas, previsoes_manchas.c.mancha_id == Mancha.id)
        .where(previsoes_manchas.c.previsao_id == previsao_id)
    )
    if acao is not None:
        consulta = consulta.where(Mancha.acao == acao)
    return db.execute(consulta.order_by(Mancha.id)).all()


def areas_geojson(db: Session, previsao_id: int, acao: Acao | None = None) -> dict:
    """Áreas de uma previsão como GeoJSON (FeatureCollection), pronto para o mapa.

    Previsões do MARÉ leem das manchas reaproveitáveis; as demais, de previsoes_areas.
    A resposta tem o mesmo formato nos dois casos (area_id = id da mancha no MARÉ).
    """
    previsao = db.get(Previsao, previsao_id)
    if previsao is not None and previsao.origem == OrigemPrevisao.modelo_mare:
        linhas = _areas_das_manchas(db, previsao_id, acao)
        return {"type": "FeatureCollection", "features": [_feature(*linha) for linha in linhas]}

    consulta = select(
        PrevisaoArea.id,
        PrevisaoArea.previsao_id,
        PrevisaoArea.acao,
        func.ST_AsGeoJSON(PrevisaoArea.geom, 6),
    ).where(PrevisaoArea.previsao_id == previsao_id)
    if acao is not None:
        consulta = consulta.where(PrevisaoArea.acao == acao)

    linhas = db.execute(consulta.order_by(PrevisaoArea.id)).all()
    return {"type": "FeatureCollection", "features": [_feature(*linha) for linha in linhas]}


def buscar_area_geojson(db: Session, area_id: int) -> dict | None:
    """Uma área como GeoJSON (Feature)."""
    linha = db.execute(
        select(
            PrevisaoArea.id,
            PrevisaoArea.previsao_id,
            PrevisaoArea.acao,
            func.ST_AsGeoJSON(PrevisaoArea.geom, 6),
        ).where(PrevisaoArea.id == area_id)
    ).first()
    return _feature(*linha) if linha else None


def ultima(db: Session, status: StatusPrevisao | None = None) -> Previsao | None:
    """A previsão do MARÉ mais recente na versão exibida (opcionalmente só de um status)."""
    consulta = (
        select(Previsao)
        .join(ExecucaoModelo, ExecucaoModelo.id == Previsao.execucao_id)
        .where(Previsao.origem == OrigemPrevisao.modelo_mare, da_versao_exibida())
        .order_by(Previsao.criada_em.desc(), Previsao.horizonte_dias, Previsao.id)
        .limit(1)
    )
    if status is not None:
        consulta = consulta.where(Previsao.status == status)
    return db.scalars(consulta).first()
