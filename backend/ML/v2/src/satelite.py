"""Água observada por satélite (Sentinel-2 L2A) na grade de 10 m do MDT, em dezenas de datas com níveis diferentes.
Água = MNDWI > 0 ou NDWI > 0 com SCL válido. Cidade densa e vegetação alta escondem água: serve para área aberta."""
import json, sys, time
from comum import *
import rasterio, requests
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
import series as S
OUT = BRUTO / "satelite/s2"; OUT.mkdir(exist_ok=True, parents=True)


def nivel_laranjal():
    """Nível no Laranjal nas leituras 7h/17h; na lacuna de mai-set/2024 usa Porto + deslocamentos (marcado)."""
    L, _ = S.leituras("87955000"); return L.dropna()


def token(col, cache={}):
    if col not in cache or time.time() - cache[col][1] > 1500:
        cache[col] = (requests.get(f"https://planetarycomputer.microsoft.com/api/sas/v1/token/{col}", timeout=60).json()["token"], time.time())
    return cache[col][0]


def le(url, tr, shape, crs, r):
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY=4, GDAL_HTTP_RETRY_DELAY=3, GDAL_HTTP_TIMEOUT=60):
        with rasterio.open("/vsicurl/" + url) as s, WarpedVRT(s, crs=crs, transform=tr, width=shape[1], height=shape[0], resampling=r) as v:
            return v.read(1)


def baixar(n_altos=70, n_normais=40):
    z, tr, crs = grade(); L = nivel_laranjal(); Ld = L.resample("D").mean()
    fs = [f for f in json.loads((BRUTO / "satelite/cenas.json").read_text()) if f["collection"] == "sentinel-2-l2a" and "T22HCK" in f["id"]]
    c = pd.DataFrame([dict(id=f["id"], t=pd.Timestamp(f["properties"]["datetime"]).tz_localize(None), nuvem=f["properties"]["eo:cloud_cover"], base=float(f["properties"].get("s2:processing_baseline", 4)), f=i) for i, f in enumerate(fs)])
    c["dia"] = c.t.dt.normalize(); c["nivel"] = Ld.reindex(c.dia).values
    c = c.sort_values("nuvem").drop_duplicates("dia")
    cheia = c[(c.dia >= "2024-05-01") & (c.dia <= "2024-07-15") | (c.dia >= "2026-07-01") & (c.dia <= "2026-10-15")]
    sel = pd.concat([cheia, c.sort_values("nivel", ascending=False).head(n_altos), c.sample(min(n_normais, len(c)), random_state=1)]).drop_duplicates("id")
    print("candidatas", len(c), "selecionadas", len(sel), flush=True); tab = []
    for _, r in sel.iterrows():
        dest = OUT / f"{r.dia.date()}.npz"
        if not dest.exists():
            try:
                a = fs[r.f]["assets"]; u = lambda b: a[b]["href"] + "?" + token("sentinel-2-l2a")
                scl = le(u("SCL"), tr, z.shape, crs, Resampling.nearest)
                ok = np.isin(scl, [2, 4, 5, 6, 7, 11])
                frac = ok[np.isfinite(z)].mean()
                if frac < .5:
                    np.savez_compressed(dest, frac=frac); continue
                off = 1000 if r.base >= 4 else 0
                g, n, s = [np.clip(le(u(b), tr, z.shape, crs, Resampling.bilinear).astype("float32") - off, 1, None) for b in ("B03", "B08", "B11")]
                mndwi, ndwi = (g - s) / (g + s), (g - n) / (g + n)
                np.savez_compressed(dest, frac=frac, ok=ok, agua=((mndwi > 0) | (ndwi > 0)) & ok, mndwi=mndwi.astype("float16"), ndwi=ndwi.astype("float16"))
            except Exception as e:
                print("falha", r.id[:30], str(e)[:100], flush=True); continue
        d = np.load(dest)
        if "agua" in d: tab.append(dict(dia=r.dia, nivel_laranjal=r.nivel, valido=float(d["frac"]), agua_km2=float((d["agua"] & np.isfinite(z)).sum() / 1e4), id=r.id)); print(tab[-1]["dia"].date(), tab[-1]["nivel_laranjal"], round(tab[-1]["valido"], 2), tab[-1]["agua_km2"], flush=True)
    pd.DataFrame(tab).sort_values("dia").to_csv(PROC / "cenas_s2.csv", index=False); print("FIM", len(tab))


if __name__ == "__main__": baixar(*map(int, sys.argv[1:]))
