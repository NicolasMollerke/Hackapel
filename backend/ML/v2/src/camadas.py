"""Camadas fixas do mapa da central: o que foi observado em maio/2024 e a infraestrutura do pacote.

Uso: .venv/bin/python src/camadas.py   -> resultados/app/camadas.json (sem rede; só muda se os modelos mudarem)
"""
import json

import numpy as np
import pandas as pd

from pacote import MODELOS, V2, Pacote

# bits gravados por mapa.py em observado_2024_mapa.npz
FONTES = {"prefeitura": (1, "Mapa da Prefeitura", "Área alagada em maio de 2024 informada pela Prefeitura de Pelotas."),
          "ufpel": (2, "Mapa da UFPel", "Área alagada em maio de 2024 mapeada pela UFPel."),
          "satelite": (4, "Satélite em 26/05/2024", "Água vista pelo Sentinel-2 em 26/05/2024, depois do pico. Inclui corpos d'água permanentes.")}


def vetorizar(mascara, tr):
    from rasterio.features import shapes, sieve
    from rasterio.warp import transform_geom
    from shapely import make_valid, set_precision, union_all
    from shapely.geometry import mapping, shape
    z = sieve(mascara.astype("uint8"), 8)
    u = union_all([shape(g) for g, _ in shapes(z, mask=z == 1, transform=tr)])
    g = make_valid(set_precision(shape(transform_geom("EPSG:3857", "EPSG:4326", mapping(u.simplify(20)))), 1e-5))
    # Web Mercator estica as distâncias em 1/cos(latitude): corrige para a área real.
    return dict(area_km2=round(float(u.area * np.cos(np.radians(g.centroid.y)) ** 2 / 1e6), 2), geometry=mapping(g))


def main():
    P = Pacote(); obs = np.load(MODELOS / "observado_2024_mapa.npz")["obs"]
    # O raster observado foi gravado por mapa.py em Web Mercator: a mesma conta devolve a posição dele.
    from rasterio.warp import calculate_default_transform
    H, W = P.shape; tr = P.tr; lim = (tr.c, tr.f + H * tr.e, tr.c + W * tr.a, tr.f)
    tr, largura, altura = calculate_default_transform(P.crs, "EPSG:3857", W, H, *lim, resolution=24)
    if obs.shape != (altura, largura):
        raise SystemExit(f"Grade inesperada: {obs.shape}, esperava {(altura, largura)}")
    o = {}
    for k, (bit, nome, nota) in FONTES.items():
        m = (obs & bit) > 0
        if m.any():
            o[k] = dict(nome=nome, nota=nota, **vetorizar(m, tr))
    inf = pd.read_csv(MODELOS / "infraestrutura.csv")
    s = dict(observado_2024=o, resolucao_m=20, infraestrutura=[
        dict(nome=r.nome, tipo=r.tipo, lon=round(r.lon, 5), lat=round(r.lat, 5), fonte=r.fonte) for r in inf.itertuples()])
    f = V2 / "resultados/app/camadas.json"
    f.write_text(json.dumps(s, ensure_ascii=False, separators=(",", ":")))
    print(f, f.stat().st_size // 1024, "KB", {k: v["area_km2"] for k, v in o.items()}, len(s["infraestrutura"]))


if __name__ == "__main__":
    main()
