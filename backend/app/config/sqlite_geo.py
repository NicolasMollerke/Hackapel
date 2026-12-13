"""Demonstração local sem PostgreSQL: funções do PostGIS usadas pela API, refeitas com shapely.

Só é carregado quando DATABASE_URL começa com sqlite. As geometrias ficam em WKB na coluna.
A produção continua no PostGIS; aqui existe só o que as consultas da API chamam.
"""

import json
import math
import sqlite3

import shapely
from shapely.geometry import mapping, shape
from sqlalchemy import event, text

# Nome no PostGIS e nome que o GeoAlchemy2 usa ao compilar para SQLite (SpatiaLite).
_GRAUS_M = 111_320.0


def _geom(valor):
    return None if valor is None else shapely.from_wkb(bytes(valor))


def _wkb(geom):
    return None if geom is None else shapely.to_wkb(geom)


def _nulo(funcao):
    """Como no SQL: qualquer argumento NULL devolve NULL."""
    return lambda *args: None if any(a is None for a in args) else funcao(*args)


def _arredondar(coords, casas: int):
    if isinstance(coords, (list, tuple)) and coords and isinstance(coords[0], (int, float)):
        return [round(c, casas) for c in coords]
    return [_arredondar(c, casas) for c in coords]


def _as_geojson(valor, casas=15):
    g = mapping(_geom(valor))
    return json.dumps({"type": g["type"], "coordinates": _arredondar(g["coordinates"], casas)})


def area_m2(geom) -> float:
    """Área aproximada em m² de uma geometria em graus (projeção local; erro abaixo de 1% em Pelotas)."""
    if geom.is_empty:
        return 0.0
    return geom.area * _GRAUS_M**2 * math.cos(math.radians(geom.centroid.y))


def preparar_geometria(geometrias: list[dict], tolerancia_m: float, grade: float):
    """Une, simplifica e arredonda, como o SQL_MANCHA do importador faz no PostGIS. Devolve WKB ou None."""
    g = shapely.make_valid(shapely.union_all([shapely.make_valid(shape(x)) for x in geometrias]))
    g = shapely.set_precision(g.simplify(tolerancia_m / _GRAUS_M, preserve_topology=True), grade)
    partes = [p for p in shapely.get_parts(shapely.make_valid(g)) if p.geom_type in ("Polygon", "MultiPolygon")]
    partes = [q for p in partes for q in shapely.get_parts(p) if not q.is_empty]
    return shapely.to_wkb(shapely.multipolygons(partes)) if partes else None


_FUNCOES = {
    ("ST_AsGeoJSON", "AsGeoJSON"): (-1, _as_geojson),
    ("ST_SimplifyPreserveTopology", "SimplifyPreserveTopology"): (
        2, lambda g, t: _wkb(_geom(g).simplify(t, preserve_topology=True))),
    ("ST_MakePoint", "MakePoint"): (2, lambda x, y: _wkb(shapely.Point(x, y))),
    ("ST_AsEWKB", "AsEWKB"): (1, lambda g: g),
    ("ST_SetSRID", "SetSRID"): (2, lambda g, srid: g),
    ("ST_Covers", "Covers"): (2, lambda a, b: int(_geom(a).covers(_geom(b)))),
    ("ST_Intersects", "Intersects"): (2, lambda a, b: int(_geom(a).intersects(_geom(b)))),
    ("ST_GeomFromGeoJSON", "GeomFromGeoJSON"): (1, lambda t: _wkb(shape(json.loads(t)))),
    # Chamadas do GeoAlchemy2 ao criar tabelas com geometria (SpatiaLite): nada a fazer aqui.
    ("RecoverGeometryColumn",): (-1, lambda *a: 1),
    ("CreateSpatialIndex",): (-1, lambda *a: 1),
    ("DisableSpatialIndex",): (-1, lambda *a: 1),
    ("DiscardGeometryColumn",): (-1, lambda *a: 1),
    ("CheckSpatialIndex",): (-1, lambda *a: None),
}


def areas_sugeridas(db, previsao_id: int, area_minima_m2: float) -> list[dict]:
    """O mesmo que _SQL_AREAS_SUGERIDAS (alertas_repositories), com shapely."""
    from sqlalchemy import select

    from app.models.mare import Mancha, previsoes_manchas
    from app.models.microrregiao import Microrregiao
    from app.models.previsao import Acao, PrevisaoArea

    gravidade = {Acao.evacuar: 3, Acao.preparar_saida: 2, Acao.atencao: 1}
    areas = [(a, _geom(g.data)) for a, g in db.execute(
        select(Mancha.acao, Mancha.geom).join(previsoes_manchas, previsoes_manchas.c.mancha_id == Mancha.id)
        .where(previsoes_manchas.c.previsao_id == previsao_id)
        .union_all(select(PrevisaoArea.acao, PrevisaoArea.geom).where(PrevisaoArea.previsao_id == previsao_id))
    )]
    saida = []
    for m in db.scalars(select(Microrregiao)):
        geom, por_acao = _geom(m.geom.data), {}
        for acao, g in areas:
            if geom.intersects(g):
                por_acao[acao] = por_acao.get(acao, 0) + area_m2(geom.intersection(g))
        validas = {a: v for a, v in por_acao.items() if v >= area_minima_m2}
        if validas:
            saida.append({"id": m.id, "codigo": m.codigo, "nome": m.nome, "macrorregiao": m.macrorregiao,
                          "acao": max(validas, key=gravidade.get), "area_atingida_m2": round(sum(validas.values()))})
    return sorted(saida, key=lambda s: (-gravidade[s["acao"]], -s["area_atingida_m2"]))


def ativar(engine) -> None:
    @event.listens_for(engine, "connect")
    def _conectar(conexao: sqlite3.Connection, _registro):
        for nomes, (n, funcao) in _FUNCOES.items():
            for nome in nomes:
                conexao.create_function(nome, n, _nulo(funcao), deterministic=True)
        conexao.execute("PRAGMA foreign_keys=ON")
        conexao.execute("PRAGMA journal_mode=WAL")
        conexao.execute("PRAGMA busy_timeout=15000")


def criar_esquema(engine, base) -> list[str]:
    """Cria as tabelas que faltam e acrescenta as colunas novas. Não apaga nem altera o que existe."""
    base.metadata.create_all(engine)
    novas = []
    with engine.begin() as con:
        for tabela in base.metadata.sorted_tables:
            existentes = {linha[1] for linha in con.execute(text(f'PRAGMA table_info("{tabela.name}")'))}
            for coluna in tabela.columns:
                if coluna.name not in existentes:
                    tipo = coluna.type.compile(engine.dialect)
                    con.execute(text(f'ALTER TABLE "{tabela.name}" ADD COLUMN "{coluna.name}" {tipo}'))
                    novas.append(f"{tabela.name}.{coluna.name}")
    return novas
