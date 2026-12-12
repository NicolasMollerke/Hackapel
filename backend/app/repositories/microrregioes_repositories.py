import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.microrregiao import Microrregiao

# Tolerância da simplificação em graus (~10 m em Pelotas): leve para o mapa do app.
TOLERANCIA_SIMPLIFICACAO = 0.0001


def listar(db: Session) -> list[Microrregiao]:
    """Microrregiões sem geometria (só as colunas da lista)."""
    consulta = select(
        Microrregiao.id, Microrregiao.codigo, Microrregiao.nome, Microrregiao.macrorregiao
    ).order_by(Microrregiao.macrorregiao, Microrregiao.nome)
    return list(db.execute(consulta).all())


def geojson(db: Session) -> dict:
    """Microrregiões como GeoJSON (FeatureCollection) com geometria simplificada."""
    geom_simplificada = func.ST_AsGeoJSON(
        func.ST_SimplifyPreserveTopology(Microrregiao.geom, TOLERANCIA_SIMPLIFICACAO), 6
    )
    linhas = db.execute(
        select(
            Microrregiao.id,
            Microrregiao.codigo,
            Microrregiao.nome,
            Microrregiao.codigo_macro,
            Microrregiao.macrorregiao,
            geom_simplificada,
        ).order_by(Microrregiao.id)
    ).all()
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": id_,
                "properties": {
                    "id": id_,
                    "codigo": codigo,
                    "nome": nome,
                    "codigo_macro": codigo_macro,
                    "macrorregiao": macrorregiao,
                },
                "geometry": json.loads(geom),
            }
            for id_, codigo, nome, codigo_macro, macrorregiao, geom in linhas
        ],
    }


def na_posicao(db: Session, lat: float, lon: float) -> Microrregiao | None:
    """Microrregião que contém o ponto (inclui a borda), ou None."""
    ponto = func.ST_SetSRID(func.ST_MakePoint(lon, lat), 4326)
    consulta = (
        select(Microrregiao)
        .where(func.ST_Covers(Microrregiao.geom, ponto))
        .order_by(Microrregiao.id)
        .limit(1)
    )
    return db.scalars(consulta).first()
