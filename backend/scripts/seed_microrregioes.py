"""Carrega as microrregiões de Pelotas (seed/microrregioes.geojson) no banco.

Idempotente: faz upsert pelo código. Rodar de novo atualiza nome, macrorregião e
geometria das que já existem e só insere as novas; nada é apagado (os alertas
apontam para estas linhas).

Uso (na pasta backend, com o .venv ativo e as migrations aplicadas):
    python -m scripts.seed_microrregioes
"""

import json
from pathlib import Path

from sqlalchemy import literal_column, text
from sqlalchemy.dialects.postgresql import insert

from app.config.database import SessionLocal
from app.models.microrregiao import Microrregiao
from scripts.seed_previsao import geometria_sql

ENTRADA = Path(__file__).resolve().parents[1] / "seed" / "microrregioes.geojson"


def semear_sqlite(db) -> int:
    """Banco de demonstração: insere as que faltam. Sem commit."""
    from shapely import to_wkb
    from shapely.geometry import MultiPolygon, shape
    from sqlalchemy import select

    existentes = set(db.scalars(select(Microrregiao.codigo)))
    novas = []
    for f in json.loads(ENTRADA.read_text(encoding="utf-8"))["features"]:
        p, g = f["properties"], shape(f["geometry"])
        if p["codigo"] not in existentes:
            g = g if g.geom_type == "MultiPolygon" else MultiPolygon([g])
            novas.append({"codigo": p["codigo"], "nome": p["nome"], "codigo_macro": p["codigo_macro"],
                          "macro": p["macrorregiao"], "geom": to_wkb(g)})
    if novas:
        db.execute(text("INSERT INTO microrregioes (codigo, nome, codigo_macro, macrorregiao, geom) "
                        "VALUES (:codigo, :nome, :codigo_macro, :macro, :geom)"), novas)
    return len(novas)


def main() -> None:
    dados = json.loads(ENTRADA.read_text(encoding="utf-8"))
    linhas = [
        {
            "codigo": f["properties"]["codigo"],
            "nome": f["properties"]["nome"],
            "codigo_macro": f["properties"]["codigo_macro"],
            "macrorregiao": f["properties"]["macrorregiao"],
            "geom": geometria_sql(f["geometry"]),
        }
        for f in dados["features"]
    ]

    comando = insert(Microrregiao).values(linhas)
    comando = comando.on_conflict_do_update(
        constraint="uq_microrregioes_codigo",
        set_={
            "nome": comando.excluded.nome,
            "codigo_macro": comando.excluded.codigo_macro,
            "macrorregiao": comando.excluded.macrorregiao,
            "geom": comando.excluded.geom,
        },
    ).returning(
        Microrregiao.id,
        # xmax = 0 só nas linhas recém-inseridas (nas atualizadas ele é preenchido).
        literal_column("(xmax = 0)").label("inserida"),
    )

    with SessionLocal() as db:
        resultado = db.execute(comando).all()
        db.commit()

    inseridas = sum(1 for _, inserida in resultado if inserida)
    print(
        f"{len(resultado)} microrregiões no arquivo: {inseridas} inseridas, "
        f"{len(resultado) - inseridas} atualizadas."
    )


if __name__ == "__main__":
    main()
