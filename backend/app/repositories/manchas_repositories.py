"""Gravação das manchas, igual para o importador (rodadas) e para a API (ajustes)."""

import json

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config.manchas import CRS_METRICO, GRADE_GRAUS, ORDEM_ACOES, PROFUNDIDADE_PARA_ACAO, TOLERANCIA_M
from app.models.mare import Mancha

_COLUNAS = "versao_modelo, cenario_dique, cenario, chave, parametros, nivel_regua_m, acao, geom"

_SQL_POSTGIS = f"""
INSERT INTO manchas ({_COLUNAS})
SELECT :versao, CAST(:dique AS cenario_dique), :cenario, :chave, CAST(:parametros AS jsonb), :nivel,
       CAST(:acao AS acao_alerta), g
FROM (
    SELECT ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_ReducePrecision(
        ST_Transform(
            ST_SimplifyPreserveTopology(
                ST_Transform(
                    ST_Union(ARRAY(
                        SELECT ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(j), 4326))
                        FROM unnest(CAST(:geometrias AS text[])) AS j
                    )),
                    :crs_metrico),
                :tolerancia),
            4326),
        :grade)), 3)) AS g
) AS s
WHERE NOT ST_IsEmpty(g)
ON CONFLICT DO NOTHING
"""

_SQL_SQLITE = f"""
INSERT INTO manchas ({_COLUNAS}, criada_em)
VALUES (:versao, :dique, :cenario, :chave, :parametros, :nivel, :acao, :geom, CURRENT_TIMESTAMP)
ON CONFLICT DO NOTHING
"""


def por_acao(mancha: list[dict]) -> dict[str, list[dict]]:
    """[{profundidade, geometry}] do modelo -> {ação: [geometrias]}."""
    saida: dict[str, list[dict]] = {}
    for m in mancha:
        saida.setdefault(PROFUNDIDADE_PARA_ACAO[m["profundidade"]], []).append(m["geometry"])
    return {a: saida[a] for a in ORDEM_ACOES if a in saida}


def inserir(db: Session, *, versao: str, nivel, acao: str, geometrias: list[dict], dique: str | None = None,
            cenario: str | None = None, chave: str | None = None, parametros: dict | None = None) -> None:
    valores = {
        "versao": versao, "dique": dique, "cenario": cenario, "chave": chave, "nivel": nivel, "acao": acao,
        "parametros": None if parametros is None else json.dumps(parametros, ensure_ascii=False),
    }
    if db.get_bind().dialect.name == "sqlite":
        from app.config.sqlite_geo import preparar_geometria

        geom = preparar_geometria(geometrias, TOLERANCIA_M, GRADE_GRAUS)
        if geom is not None:
            db.execute(text(_SQL_SQLITE), {**valores, "nivel": float(nivel), "geom": geom})
        return
    db.execute(text(_SQL_POSTGIS), {
        **valores, "geometrias": [json.dumps(g) for g in geometrias],
        "crs_metrico": CRS_METRICO, "tolerancia": TOLERANCIA_M, "grade": GRADE_GRAUS,
    })


def garantir_por_chave(db: Session, versao: str, chave: str, parametros: dict, mancha: list[dict],
                       dique: str | None) -> tuple[list[int], bool]:
    """Ids das manchas da chave, gravando se for a primeira vez. Devolve (ids, gravou)."""
    consulta = select(Mancha.id).where(Mancha.chave == chave).order_by(Mancha.id)
    ids = list(db.scalars(consulta))
    grupos = por_acao(mancha)
    if ids or not grupos:
        return ids, False
    for acao, geometrias in grupos.items():
        inserir(db, versao=versao, nivel=parametros["nivel_mm"] / 1000, acao=acao, geometrias=geometrias,
                dique=dique, cenario=parametros["cenario"], chave=chave, parametros=parametros)
    db.flush()
    return list(db.scalars(consulta)), True
