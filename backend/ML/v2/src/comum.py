"""Caminhos, grade de 10 m e camadas base. Os dados municipais originais são SÓ LIDOS da pasta indicada em MARE_DADOS."""
import os, sys
from pathlib import Path
import numpy as np, pandas as pd
V2 = Path(__file__).resolve().parents[1]
ML = V2.parent
DADOS = Path(os.environ.get("MARE_DADOS", ML.parents[2] / "jupyter/dados"))   # MDT, cadastros e KMLs do kit (fora do git)
BRUTO, PROC, MODELOS, MET, RES, MAPAS, COMP, EXP = (V2 / p for p in ("dados_brutos", "dados_processados", "modelos", "metricas", "resultados", "mapas", "comparacoes", "experimentos"))
sys.path.insert(0, str(ML))
import pelotas_motor as pm  # motor v1, sem alteração  # noqa: E402
DESLOC_PORTO = -0.17        # v1: calibrado com o mapa de 2024 (régua do Porto -> MDT)
ZERO_LARANJAL = -0.016      # SGB, nota técnica de zeros ortométricos (datum Imbituba), estação 87955000
RES_M = 10


def grade(res=RES_M):
    f = PROC / f"mdt_{res}m.npz"
    if not f.exists():
        PROC.mkdir(exist_ok=True)
        z, tr, crs = pm.ler_mdt(DADOS / "mdt_50cm_2015_mosaico32bts.tif", res)
        np.savez_compressed(f, z=z, tr=np.array(tr)[:6], crs=str(crs))
    from rasterio.transform import Affine
    g = np.load(f); return g["z"], Affine(*g["tr"]), str(g["crs"])


def kml(arq, crs):
    import geopandas as gpd, xml.etree.ElementTree as ET
    from shapely.geometry import Polygon
    anel = lambda a: [tuple(map(float, t.split(",")[:2])) for t in a.findtext(".//{*}coordinates").split()]
    g = [Polygon(anel(p.find("{*}outerBoundaryIs")), [anel(i) for i in p.findall("{*}innerBoundaryIs")]) for p in ET.parse(arq).findall(".//{*}Polygon")]
    g = gpd.GeoDataFrame(geometry=g, crs=4326); g["geometry"] = g.geometry.make_valid(); return g.to_crs(crs)


def raster(g, shape, tr):
    from rasterio.features import rasterize
    return rasterize([(x, 1) for x in g.geometry if not x.is_empty], out_shape=shape, transform=tr).astype(bool)


def casas():
    """165.896 domicílios particulares (CNEFE 2022), com a marca do cadastro de 2024 e a faixa do dique."""
    f = PROC / "casas.parquet"
    if f.exists():
        return pd.read_parquet(f)
    import xml.etree.ElementTree as ET, geopandas as gpd, shapely
    z, tr, crs = grade()
    c, _ = pm.ler_domicilios(DADOS, crs); c = c[c.domicilio].reset_index(drop=True)
    norm = lambda v: str(int(float(v)))
    ref = set()
    for _, p in ET.iterparse(DADOS / "multirrisco/residencias.kml"):
        if p.tag.endswith("}Placemark"):
            d = {a.get("name"): a.text for a in p.findall(".//{*}SimpleData")}
            if d.get("COD_ESPECI") == "Domicílio particular": ref.add(norm(d["COD_UNICO_"]))
            p.clear()
    o = pd.DataFrame(dict(x=c.geometry.x, y=c.geometry.y, bairro=c.bairro, cadastro=c.COD_UNICO_.map(norm).isin(ref)))
    dq = pm.ler_diques(DADOS / "validacao", crs)
    for l, n in [("Dentro do Dique", "dentro"), ("Fora do Dique", "fora")]:
        u = dq[dq.local == l].geometry.union_all(); shapely.prepare(u); o[n] = shapely.intersects(u, c.geometry.values)
    r, k = np.floor((o.y - tr.f) / tr.e).astype(int), np.floor((o.x - tr.c) / tr.a).astype(int)
    ok = (r >= 0) & (r < z.shape[0]) & (k >= 0) & (k < z.shape[1])
    o["pix"] = np.where(ok, r * z.shape[1] + k, -1); o["elev"] = np.where(ok, z.ravel()[o.pix.clip(lower=0)], np.nan)
    o.to_parquet(f); return o
