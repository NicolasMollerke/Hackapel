"""Monta o pacote estático da previsão (modelos/terreno_v2.npz): zonas, compartimentos, casas por microrregião, infraestrutura e calibração."""
import json
from modulo_b import *
from nucleo import *
import geopandas as gpd, joblib
from scipy.optimize import minimize
from scipy import ndimage as ndi
MR = ML.parent / "seed/microrregioes.geojson"; COL = DADOS.parent / "modelo_colega/pelotas-resiliente/data/raw"


def calibrar(m, y):
    """Curva com piso: P = piso + (1 - piso) * sigmoide. O piso é o que alagou sem ligação com o nível (chuva, drenagem, borda do polígono)."""
    def nll(t):
        a, d, s = 1 / (1 + np.exp(-t[0])), t[1], np.exp(t[2]); p = np.clip(a + (1 - a) / (1 + np.exp(-np.clip((m - d) / s, -40, 40))), 1e-6, 1 - 1e-6); return -np.mean(np.where(y, np.log(p), np.log(1 - p)))
    r = minimize(nll, [-3, .15, -2], method="Nelder-Mead", options=dict(maxiter=2000)); return dict(piso=float(1 / (1 + np.exp(-r.x[0]))), desvio=float(r.x[1]), tau=float(np.exp(r.x[2])), nll=float(r.fun))


def bacias(z, comp):
    """Área que escoa para cada compartimento (D8 no terreno preenchido)."""
    import tempfile, rasterio, _np_compat; from pysheds.grid import Grid; _, tr, crs = grade(); v = np.isfinite(z)
    with tempfile.NamedTemporaryFile(suffix=".tif") as t:
        with rasterio.open(t.name, "w", driver="GTiff", height=z.shape[0], width=z.shape[1], count=1, dtype="float64", crs=crs, transform=tr, nodata=-9999.) as s: s.write(np.where(v, z, -9999.).astype("float64"), 1)
        g = Grid.from_raster(t.name); d = g.read_raster(t.name)
    fd = np.asarray(g.flowdir(g.resolve_flats(g.fill_depressions(g.fill_pits(d))))); D = {64: (-1, 0), 128: (-1, 1), 1: (0, 1), 2: (1, 1), 4: (1, 0), 8: (1, -1), 16: (0, -1), 32: (-1, -1)}
    H, W = z.shape; ix = np.arange(H * W).reshape(H, W); nx = ix.copy()
    for c, (a, b) in D.items(): i, j = np.where(fd == c); i2, j2 = np.clip(i + a, 0, H - 1), np.clip(j + b, 0, W - 1); nx[i, j] = ix[i2, j2]
    lab = comp.ravel().astype("int32").copy(); nx = nx.ravel(); nx = np.where(lab > 0, np.arange(H * W), nx)
    for _ in range(14): nx = nx[nx]                              # salto de ponteiros: 2^14 passos
    return np.where(v.ravel(), lab[nx], 0).reshape(H, W)


def main():
    Z = np.load(PROC / "zonas_10m.npz"); T = np.load(PROC / "terreno_10m.npz"); z, tr, crs = grade(); c = dados(); p = c.pix.values; y = c.cadastro.values; comp = Z["comp"]; co = comp.ravel()[p] > 0; b = Z["contida"].ravel()[p]
    d = (b <= 5) & ~co; m = PICO_MDT - b; cal = calibrar(m[d], y[d]); g = c.grupo.values; q = np.zeros(len(y)); L = []
    for a, v in GroupKFold(5).split(np.where(d)[0], y[d], g[d]):
        i = np.where(d)[0]; k = calibrar(m[i[a]], y[i[a]]); q[i[v]] = k["piso"] + (1 - k["piso"]) * curva(m[i[v]], k); L.append(k)
    cal["dobras"] = [{a: round(v, 3) for a, v in k.items()} for k in L]; cal["fora_da_dobra"] = {k: float(v) for k, v in avaliar(y[d], q[d], q[d] >= .5).items()}; q[co] = 0; cal["cidade_inteira_cenario_A"] = {k: float(v) for k, v in avaliar(y, q, q >= .5).items()}
    print("calibração", {k: cal[k] for k in ("piso", "desvio", "tau")}); print({k: round(v, 3) for k, v in cal["fora_da_dobra"].items()}); print("cidade inteira, cenário A, fora da dobra:", {k: round(v, 3) for k, v in cal["cidade_inteira_cenario_A"].items()})
    n = int(comp.max()); B = bacias(z, comp); niv = np.arange(-.5, 6, .02); vol = np.zeros((n + 1, len(niv))); fundo = np.zeros(n + 1); bac = np.zeros(n + 1); imp = np.zeros(n + 1)
    for i in range(1, n + 1):
        zc = Z["cota"][comp == i]; zc = zc[np.isfinite(zc)]; vol[i] = [np.clip(h - zc, 0, None).sum() * 100 for h in niv]; fundo[i] = np.percentile(zc, 2); bac[i] = (B == i).sum() * 100; imp[i] = np.nanmean(T["imperm"][B == i])
    vr = bac * (.05 + .9 * imp); bomba = 16.5 * vr / vr.sum()     # m3/s: soma das casas publicada pela imprensa, SEM confirmação do SANEP; rateio por escoamento é hipótese
    print(pd.DataFrame(dict(area_km2=np.bincount(comp.ravel(), minlength=n + 1) * 1e-4, bacia_km2=bac / 1e6, imperm=imp, fundo=fundo, bomba=bomba, casas=np.bincount(comp.ravel()[p], minlength=n + 1), cad=np.bincount(comp.ravel()[p], weights=y, minlength=n + 1)))[1:].round(2).to_string())
    mr = gpd.read_file(MR).to_crs(crs); pts = gpd.GeoDataFrame(c[["x", "y"]], geometry=gpd.points_from_xy(c.x, c.y), crs=crs); j = gpd.sjoin(pts, mr[["codigo", "geometry"]], predicate="within", how="left"); j = j[~j.index.duplicated()]; cod = list(mr.codigo); mid = j.codigo.map({k: i for i, k in enumerate(cod)}).fillna(-1).astype(int).values
    C = pd.DataFrame(dict(pix=p, mr=mid, cad=y)).groupby(["pix", "mr"]).cad.agg(["size", "sum"]).reset_index()
    inf = []
    for arq, tipo in [("HOSPITAIS.kml", "hospital"), ("UBS.kml", "UBS"), ("ESCOLAS_MUNICIPAIS.kml", "escola"), ("ESCOLAS_ESTADUAIS.kml", "escola"), ("ESCOLAS_PARTICULARES.kml", "escola")]:
        if (COL / arq).exists():
            import xml.etree.ElementTree as ET
            for k in ET.parse(COL / arq).findall(".//{*}Placemark"):
                q_ = k.find(".//{*}Point/{*}coordinates"); nm = k.findtext("{*}name") or next((s.text for s in k.findall(".//{*}SimpleData") if "nome" in (s.get("name") or "").lower() and s.text), None)
                if q_ is not None: lo, la = map(float, q_.text.strip().split(",")[:2]); inf.append(dict(nome=nm or tipo, tipo=tipo, lon=lo, lat=la, fonte="Prefeitura (kit)"))
    for e in json.loads((BRUTO / "hidrografia/osm.json").read_text())["elements"]:
        t = e.get("tags", {}); tp = "subestação de energia" if t.get("power") == "substation" else {"pumping_station": "casa de bombas", "water_works": "estação de água", "wastewater_plant": "estação de esgoto"}.get(t.get("man_made"), {"fire_station": "bombeiros", "police": "polícia"}.get(t.get("amenity")))
        if tp: pt = (e["lon"], e["lat"]) if e["type"] == "node" else ((e["bounds"]["minlon"] + e["bounds"]["maxlon"]) / 2, (e["bounds"]["minlat"] + e["bounds"]["maxlat"]) / 2); inf.append(dict(nome=t.get("name") or tp, tipo=tp, lon=pt[0], lat=pt[1], fonte="OpenStreetMap"))
    I = pd.DataFrame(inf); G = gpd.GeoSeries(gpd.points_from_xy(I.lon, I.lat), crs=4326).to_crs(crs); r, k = ((G.y - tr.f) / tr.e).astype(int), ((G.x - tr.c) / tr.a).astype(int); ok = (r >= 0) & (r < z.shape[0]) & (k >= 0) & (k < z.shape[1]); I["pix"] = np.where(ok, r * z.shape[1] + k, -1); I = I[(I.pix >= 0)]; I = I[np.isfinite(z.ravel()[I.pix])]; print("infraestrutura:", I.tipo.value_counts().to_dict())
    u16 = lambda a: np.clip(np.nan_to_num(a, nan=60) * 1000 + 1000, 0, 65535).astype("uint16")
    np.savez_compressed(MODELOS / "terreno_v2.npz", contida=u16(Z["contida"]), aberta=u16(Z["aberta"]), cota=u16(Z["cota"]), valido=np.isfinite(z), comp=comp, vol=vol, niv=niv, fundo=fundo, bacia_m2=bac, imperm=imp, bomba_m3s=bomba, casa_pix=C.pix.values.astype("int32"), casa_mr=C["mr"].values.astype("int16"), casa_n=C["size"].values.astype("int16"), casa_cad=C["sum"].values.astype("int16"), tr=np.array(tr)[:6], crs=str(crs))
    I.to_csv(MODELOS / "infraestrutura.csv", index=False); (MODELOS / "calibracao_mancha.json").write_text(json.dumps(cal, indent=1, ensure_ascii=False)); (MODELOS / "microrregioes.json").write_text(json.dumps([dict(codigo=a, nome=b_, macro=m_) for a, b_, m_ in zip(mr.codigo, mr.nome, mr.macrorregiao)], ensure_ascii=False))
    cols = CONJ["3 + drenagem e uso do solo"]; joblib.dump(dict(modelo=novo(cols).fit(c[cols].astype(float).values, y), colunas=cols, rotulo="cadastro de alagados de maio/2024"), MODELOS / "suscetibilidade_2024.joblib", compress=3)
if __name__ == "__main__": main()
