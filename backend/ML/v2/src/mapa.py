"""Mapa interativo em um arquivo HTML. Repete nucleo.py em JavaScript; domicílios só aparecem somados por microrregião."""
import base64, json, sys, zlib
import geopandas as gpd, numpy as np, pandas as pd
from rasterio.warp import reproject, Resampling, calculate_default_transform, transform_bounds
from pacote import *
from nucleo import CENARIOS
RES = V2 / "resultados"; Q0, QP = -.5, .025
q8 = lambda a: np.clip(np.round((np.nan_to_num(a, nan=9) - Q0) / QP), 0, 253).astype("uint8")
b64 = lambda a: base64.b64encode(zlib.compress(np.ascontiguousarray(a).tobytes(), 9)).decode()



# Fundo do mapa. O CARTO Positron (https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png, subdomains 'abcd', "© OpenStreetMap © CARTO")
# passou a exigir chave: sem ela, responde 200 com "API KEY REQUIRED" desenhado (testado em 12/12/2026). O OSM bloqueia HTML aberto do arquivo (sem Referer).
_ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_{}/MapServer/tile/{{z}}/{{y}}/{{x}}"
FUNDO = dict(urls=[_ESRI.format("Base"), _ESRI.format("Reference")], opcoes=dict(attribution="© OpenStreetMap, Esri, HERE, Garmin", maxZoom=19, maxNativeZoom=16))
PICO_AGUA = 2.95        # água do pico no referencial do terreno: a mesma de avaliar_cenarios (Porto 3,12 - 0,17)
REGUA_PICO = dict(porto=(3.12, "Porto 3,12 - 0,17", "Nível medido na régua do Porto em 27/05/2024, o mesmo do relatório (a telemetria horária marcou 3,13 m às 18h)."),
                  laranjal=(2.88, "Laranjal 2,88 - 0,016", "Nível medido na régua do Laranjal em maio de 2024."),
                  eclusa=(round(PICO_AGUA - sum(DESLOC["eclusa"]) / 2, 2), "Porto 3,12 - 0,17", "A Eclusa não tem leitura em 2024. Este valor é o equivalente aos 3,12 m medidos no Porto, com incerteza de cerca de 15 cm entre as réguas."))


def comparacao_2024(regua):
    """Só lê o que avaliar_cenarios.py e modulo_a_final.py gravaram; nenhuma métrica é recalculada aqui."""
    nivel, agua, nota = REGUA_PICO[regua]; d, a = (pd.read_csv(V2 / f"comparacoes/cenarios_2024_{x}.csv") for x in ("domicilios", "area")); d = d[d.agua == agua].set_index("cenario"); a = a[(a.agua == agua) & a.cenario.isin(list("ABCDE"))]; bit = {"Prefeitura": 1, "UFPel": 2, "Satélite 26/05": 4}
    cols = ["previstos", "corretos", "falsos_alarmes", "nao_identificados", "F1", "IoU"]; o = dict(nivel=nivel, nota=nota, chuva_E=float(d.chuva_mm["E"]), cadastro=10680, com_altitude=int(d.corretos["A"] + d.nao_identificados["A"]), dom=json.loads(d[cols].to_json(orient="index")),
             area={bit[m]: dict(real=float(g.observado_km2.iloc[0]), prev=g.set_index("cenario").previsto_km2.to_dict(), iou=g.set_index("cenario").IoU.to_dict()) for m, g in a.groupby("mapa")}, previsto=[])
    f = V2 / "dados_processados/a_teste_previsoes.parquet"
    if f.exists():
        p = pd.read_parquet(f); p = p[p.teste.str.startswith("Porto 2024")]; p = p.assign(alvo=p.emissao + pd.to_timedelta(p.h, "h")); alvo = p.alvo.iloc[p.obs.argmax()]
        o["previsto"] = [dict(h=int(r.h), emissao=f"{r.emissao:%d/%m %Hh}", alvo=f"{alvo:%d/%m/%Y, %Hh}", prev=float(r.prev), lo=float(r.lo), hi=float(r.hi), obs=float(r.obs), repetir=float(r.persistencia)) for r in p[(p.alvo == alvo) & p.h.isin([24, 48, 72])].sort_values("h").itertuples()]
    return o



def enchimento(P):
    """Vazão pela passagem (modulo_c_balanco.py) e curva de volume do pôlder central. None se ainda não foi calculada."""
    f = V2 / "comparacoes/enchimento_passagem.json"
    if not f.exists(): return None
    e = json.loads(f.read_text()); k = e["compartimento"]; return e | dict(vol=np.round(P.fixo["vol"][k]).astype(int).tolist(), niv=np.round(P.fixo["niv"], 3).tolist(), casas=int(P.casa_n[P.casas()["comp"] == k].sum()), passagem_Mm3=round(float(np.interp(e["cota"], P.fixo["niv"], P.fixo["vol"][k])) / 1e6, 2))


def main():
    P = Pacote(); H, W = P.shape; tr = P.tr; lim = (tr.c, tr.f + H * tr.e, tr.c + W * tr.a, tr.f)
    t2, w2, h2 = calculate_default_transform(P.crs, "EPSG:3857", W, H, *lim, resolution=24)
    def re(a, fora=255):        # 255 = sem dado; com 0 como "sem dado" o GDAL trocaria os zeros válidos por 1
        o = np.full((h2, w2), 255, "uint8"); reproject(a.astype("uint8"), o, src_transform=tr, src_crs=P.crs, dst_transform=t2, dst_crs="EPSG:3857", resampling=Resampling.nearest, dst_nodata=255); o[o == 255] = fora; return o
    ras = {k: re(np.where(P.valido, q8(v), 254)) for k, v in P.arr.items()} | {"comp": re(P.comp, 0)}; obs = np.zeros((h2, w2), "uint8"); f = V2 / "dados_processados/mapas2024.npz"
    if f.exists():                        # bits: 1 Prefeitura, 2 UFPel, 4 satélite 26/05/2024
        m = np.load(f); bits = m["prefeitura"] * 1 + m["ufpel"] * 2; s = V2 / "dados_brutos/satelite/s2/2024-05-26.npz"; bits = bits + (np.load(s)["agua"] * 4 if s.exists() else 0); obs = re(bits * P.valido, 0); np.savez_compressed(MODELOS / "observado_2024_mapa.npz", obs=obs)
    elif (MODELOS / "observado_2024_mapa.npz").exists(): obs = np.load(MODELOS / "observado_2024_mapa.npz")["obs"]
    ca = P.casas(); d = pd.DataFrame(dict(mr=P.casa_mr, k=ca["comp"], a=q8(ca["contida"]), b=q8(ca["aberta"]), z=q8(ca["cota"]), n=P.casa_n)); d = d[np.minimum(d.b, d.z) < 250].groupby(["mr", "k", "a", "b", "z"]).n.sum().reset_index()
    inf, ik = P.infra(); inf = [dict(n=r.nome, t=r.tipo, y=round(r.lat, 5), x=round(r.lon, 5), a=int(q8(ik["contida"])[i]), b=int(q8(ik["aberta"])[i]), z=int(q8(ik["cota"])[i]), k=int(ik["comp"][i])) for i, r in enumerate(inf.itertuples())]
    g = gpd.read_file(V2.parents[1] / "seed/microrregioes.geojson"); g["geometry"] = g.geometry.simplify(.0001); s_, w_, n_, e_ = (lambda b: (b[1], b[0], b[3], b[2]))(transform_bounds("EPSG:3857", 4326, t2.c, t2.f + h2 * t2.e, t2.c + w2 * t2.a, t2.f))
    prev = json.loads((RES / "previsao_enchentes.json").read_text()); reg = prev["leitura"]["regua"]
    for h in prev["horizontes"]: h["cenarios"] = {k: v.get("domicilios") for k, v in h["cenarios"].items()}
    D = dict(w=w2, h=h2, lim=[[s_, w_], [n_, e_]], q0=Q0, qp=QP, ras={k: b64(v) for k, v in ras.items()}, obs=b64(obs), casas=b64(d[["mr", "k", "a", "b", "z", "n"]].values.astype("<i2")), mr=P.mr, inf=inf, geo=json.loads(g[["codigo", "geometry"]].to_json()), prev=prev, desl=DESLOC, cal={k: P.cal[k] for k in ("desvio", "tau")}, fx={k: np.round(v, 4).tolist() for k, v in P.fixo.items() if k not in ("vol", "niv")}, vol=np.round(P.fixo["vol"][:, ::5]).astype(int).tolist(), niv=np.round(P.fixo["niv"][::5], 3).tolist(), cen=CENARIOS, regua=reg, pico=comparacao_2024(reg), fundo=FUNDO, enc=enchimento(P))
    # conferência: a fração de compartimentos e de área observada tem de sobreviver à reprojeção
    v = ras["cota"] < 254
    for nome, x, y in (("compartimentos", ras["comp"], P.comp), ("observado", obs, bits if f.exists() else None)):
        if y is not None and abs((x[v] > 0).mean() - (y[P.valido] > 0).mean()) > .01: raise SystemExit(f"Reprojeção alterou a camada {nome}")
    html = (V2 / "src/mapa_modelo.html").read_text().replace("/*DADOS*/null", json.dumps(D, ensure_ascii=False).replace("</", "<\\/")); (RES / "mapa_risco_interativo.html").write_text(html); print("mapa", round(len(html) / 1e6, 2), "MB", (h2, w2), "grupos de casas", len(d))
if __name__ == "__main__": main()
