"""Cria uma previsão de demonstração com áreas reais de Pelotas.

As áreas vêm das cotas do Decreto 7.072/2025 cruzadas com o campo "Local" (dique),
no cenário "dique resiste":
  - cota 0 a 2 m fora do dique  -> evacuar
  - cota 2 a 4 m fora do dique  -> preparar_saida
  - cotas dentro do dique       -> atencao

Uso (na pasta backend, com o .venv ativo):
    python -m scripts.seed_previsao

Depois de gravar, o script lê as áreas de volta do banco e salva em
seed/previsao_demo_do_banco.geojson, para conferir num mapa (geojson.io).
"""

import json
from pathlib import Path

from sqlalchemy import func, select

from app.config.database import SessionLocal
from app.models.previsao import Acao, CenarioDique, Previsao, PrevisaoArea, StatusPrevisao

PASTA_SEED = Path(__file__).resolve().parents[1] / "seed"
ENTRADA = PASTA_SEED / "cenario_cotas_dique_resiste.geojson"
SAIDA = PASTA_SEED / "previsao_demo_do_banco.geojson"

# Cores para o geojson.io desenhar cada área com a cor da ação.
ESTILO = {
    Acao.evacuar: "#d7263d",
    Acao.preparar_saida: "#f08c00",
    Acao.atencao: "#f5c400",
}


def geometria_sql(geometria: dict):
    """Converte GeoJSON em MultiPolygon válido do PostGIS (SRID 4326)."""
    geom = func.ST_SetSRID(func.ST_GeomFromGeoJSON(json.dumps(geometria)), 4326)
    return func.ST_Multi(func.ST_CollectionExtract(func.ST_MakeValid(geom), 3))


def main() -> None:
    cenario = json.loads(ENTRADA.read_text(encoding="utf-8"))

    with SessionLocal() as db:
        previsao = Previsao(
            horizonte_horas=120,
            nivel_canal_m=2.6,
            nivel_min_m=2.3,
            nivel_max_m=2.9,
            cenario_dique=CenarioDique.resiste,
            status=StatusPrevisao.pendente,
            entradas={
                "origem": "seed de demonstração",
                "base": "cotas do Decreto 7.072/2025 (terreno de 2015)",
                "chuva_mm_24h": 85,
                "vento": "Sul, 40 km/h",
            },
        )
        for feature in cenario["features"]:
            previsao.areas.append(
                PrevisaoArea(
                    acao=Acao(feature["properties"]["acao"]),
                    geom=geometria_sql(feature["geometry"]),
                )
            )
        db.add(previsao)
        db.commit()
        db.refresh(previsao)

        linhas = db.execute(
            select(PrevisaoArea.acao, func.ST_AsGeoJSON(PrevisaoArea.geom, 6)).where(
                PrevisaoArea.previsao_id == previsao.id
            )
        ).all()
        previsao_id = previsao.id

    resultado = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "previsao_id": previsao_id,
                    "acao": acao.value,
                    "fill": ESTILO[acao],
                    "fill-opacity": 0.45,
                    "stroke": ESTILO[acao],
                    "stroke-width": 1,
                },
                "geometry": json.loads(geom),
            }
            for acao, geom in linhas
        ],
    }
    SAIDA.write_text(json.dumps(resultado), encoding="utf-8")

    print(f"Previsão {previsao_id} criada com {len(linhas)} áreas: {[a.value for a, _ in linhas]}")
    print(f"Áreas lidas do banco salvas em: {SAIDA}")
    print("Para ver no mapa: abra geojson.io e arraste esse arquivo para a página.")


if __name__ == "__main__":
    main()
