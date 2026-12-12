import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.previsao import Acao, Previsao, PrevisaoArea, StatusPrevisao
from app.schemas.previsao import PrevisaoEntrada  # noqa: F401  (usado no POST, mais tarde)


def listar(db: Session, status: StatusPrevisao | None = None) -> list[Previsao]:
    consulta = select(Previsao).order_by(Previsao.criada_em.desc())
    if status is not None:
        consulta = consulta.where(Previsao.status == status)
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


def areas_geojson(db: Session, previsao_id: int, acao: Acao | None = None) -> dict:
    """Áreas de uma previsão como GeoJSON (FeatureCollection), pronto para o mapa."""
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
    """A previsão mais recente (opcionalmente só de um status)."""
    consulta = select(Previsao).order_by(Previsao.criada_em.desc()).limit(1)
    if status is not None:
        consulta = consulta.where(Previsao.status == status)
    return db.scalars(consulta).first()
