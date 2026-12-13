"""Atributos do terreno a 10 m: declividade, curvatura, TWI, HAND, fluxo, depressões, distância à drenagem, impermeabilização, entrada hidráulica."""
import json, requests, tempfile
import numpy as _np; _np.in1d = getattr(_np, "in1d", _np.isin)   # pysheds ainda usa o nome antigo
from comum import *
import rasterio
from scipy import ndimage as ndi
OSM = BRUTO / "hidrografia/osm.json"; WC = BRUTO / "hidrografia/worldcover_10m.npy"


def osm():
    if OSM.exists(): return json.loads(OSM.read_text())
    q = '[out:json][timeout:120];(way["waterway"](-31.83,-52.47,-31.62,-52.12);way["man_made"~"dyke|embankment"](-31.83,-52.47,-31.62,-52.12);way["embankment"="yes"](-31.83,-52.47,-31.62,-52.12);nwr["man_made"~"pumping_station|water_works|wastewater_plant"](-31.83,-52.47,-31.62,-52.12);nwr["amenity"~"hospital|clinic|school|fire_station|police"](-31.83,-52.47,-31.62,-52.12);nwr["power"="substation"](-31.83,-52.47,-31.62,-52.12););out geom;'
    for u in ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter") * 4:
        import time; time.sleep(4)
        r = requests.post(u, data={"data": q}, headers={"User-Agent": "flood-research-script"}, timeout=180)
        try: j = r.json(); j["elements"]; OSM.write_text(json.dumps(j)); return j
        except Exception: print(u, r.status_code, r.text[:80].replace("\n", " "))
    raise RuntimeError("OSM indisponível")


def worldcover():
    if WC.exists(): return np.load(WC)
    from satelite import le, token; from rasterio.enums import Resampling
    z, tr, crs = grade(); r = requests.post("https://planetarycomputer.microsoft.com/api/stac/v1/search", json=dict(collections=["esa-worldcover"], bbox=[-52.45, -31.83, -52.15, -31.66], limit=10), timeout=60).json()
    f = sorted(r["features"], key=lambda f: f["properties"].get("start_datetime") or "")[-1]; a = le(f["assets"]["map"]["href"] + "?" + token("esa-worldcover"), tr, z.shape, crs, Resampling.nearest); np.save(WC, a); print(f["id"]); return a


def linhas(cond, shape, tr, crs):
    import geopandas as gpd; from shapely.geometry import LineString; from rasterio.features import rasterize
    g = [LineString([(p["lon"], p["lat"]) for p in e["geometry"]]) for e in osm()["elements"] if e["type"] == "way" and cond(e.get("tags", {})) and len(e.get("geometry", [])) > 1]
    g = gpd.GeoSeries(g, crs=4326).to_crs(crs); return rasterize([(x, 1) for x in g], out_shape=shape, transform=tr, all_touched=True).astype(bool), len(g)


def main():
    from pysheds.grid import Grid
    z, tr, crs = grade(); v = np.isfinite(z); nod = -9999.
    with tempfile.NamedTemporaryFile(suffix=".tif") as t:
        with rasterio.open(t.name, "w", driver="GTiff", height=z.shape[0], width=z.shape[1], count=1, dtype="float64", crs=crs, transform=tr, nodata=nod) as s: s.write(np.where(v, z, nod).astype("float64"), 1)
        g = Grid.from_raster(t.name); d = g.read_raster(t.name)
    p = g.fill_pits(d); cheio = g.fill_depressions(p); inf = g.resolve_flats(cheio); fd = g.flowdir(inf); ac = g.accumulation(fd); hand = g.compute_hand(fd, inf, ac > 3000)
    zz = np.where(v, z, np.nan); zs = np.where(v, z, ndi.generic_filter(np.nan_to_num(z, nan=2.), np.mean, 1)); gy, gx = np.gradient(zs, 10); sl = np.hypot(gx, gy); ac = np.asarray(ac, "float64")
    rios, n1 = linhas(lambda t: t.get("waterway") in ("river", "stream", "canal", "drain", "ditch"), z.shape, tr, crs); dq, n2 = linhas(lambda t: t.get("man_made") in ("dyke", "embankment") or t.get("embankment") == "yes", z.shape, tr, crs)
    print("OSM: cursos d'água", n1, "diques/aterros", n2)
    W = worldcover(); c = casas(); dens = np.zeros(z.size); np.add.at(dens, c.pix[c.pix >= 0].values, 1); dens = ndi.gaussian_filter(dens.reshape(z.shape), 10) * 1e4
    E2 = np.load(PROC / "E2_em10m.npy"); E2 = np.where(E2 > 90, 6, E2); ext = ~v; rot, _ = ndi.label(ext); gr = np.bincount(rot.ravel()) >= 1e4; gr[0] = False
    T = dict(elev=z, decliv=sl, curv=ndi.laplace(ndi.gaussian_filter(zs, 1)), twi=np.log((ac + 1) * 10 / np.maximum(sl, 1e-3)), log_ac=np.log1p(ac), hand=np.asarray(hand, "float64"), depressao=np.asarray(cheio, "float64") - zs,
             relevo_local=zs - ndi.uniform_filter(zs, 31), dist_canal=ndi.distance_transform_edt(~(rios | gr[rot])) * 10, dist_agua=ndi.distance_transform_edt(~gr[rot]) * 10, dist_dique=ndi.distance_transform_edt(~dq) * 10 if n2 else np.full(z.shape, 9e3),
             imperm=ndi.uniform_filter((W == 50).astype(float), 15), umida=ndi.uniform_filter(np.isin(W, (80, 90)).astype(float), 15), dens_casas=dens, entrada=E2, sela=np.maximum(E2 - z, 0))
    T = {k: np.where(v, x, np.nan).astype("float32") for k, x in T.items()}; np.savez_compressed(PROC / "terreno_10m.npz", **T); print({k: np.nanpercentile(x, [5, 50, 95]).round(2).tolist() for k, x in T.items()})
    k = [(e.get("tags", {}).get("man_made"), e["tags"].get("name")) for e in osm()["elements"] if e.get("tags", {}).get("man_made") in ("pumping_station", "dyke", "wastewater_plant", "water_works")]; print(k[:25])
if __name__ == "__main__": main()
