"""Previsão MARÉ v2 (EXPERIMENTAL). Lê régua e previsão do tempo gratuitas, roda os cenários e grava resultados/.
Uso: python src/prever.py                                  # telemetria da Eclusa (ANA)
     python src/prever.py --nivel 2.35 --regua porto --fonte "Defesa Civil"   # leitura informada
Não envia alertas a ninguém."""
import argparse, json, time, warnings, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
import joblib, numpy as np, pandas as pd, requests
from nivel_dados import H, FUT, uv, tabela, futuro_tab
from modulo_a import xh
from baixar_meteo import PONTOS, HORA
import series as S, estado
from etapas import etapa
from nucleo import *
from pacote import *
warnings.filterwarnings("ignore")
TZ = timezone(timedelta(hours=-3)); RES = V2 / "resultados"; VERSAO = "MARÉ v2.0 (experimental)"; ATENCAO = 2.10
CLASSES = [(0, .5, "ate 0,5 m"), (.5, 1, "0,5 a 1 m"), (1, 2, "1 a 2 m"), (2, 99, "mais de 2 m")]


def baixar(url, params, tentativas=5):
    """A ANA e a Open-Meteo falham às vezes: espera 5, 10, 20 e 40 s antes de desistir."""
    for i in range(tentativas):
        try: r = requests.get(url, params=params, timeout=120); r.raise_for_status(); return r
        except requests.RequestException:
            if i == tentativas - 1: raise
            time.sleep(5 * 2**i)


def eclusa_viva():
    hoje = datetime.now(TZ).date(); r = baixar("https://telemetriaws1.ana.gov.br/ServiceANA.asmx/DadosHidrometeorologicos", params=dict(codEstacao="88690050", dataInicio=(hoje - timedelta(days=45)).strftime("%d/%m/%Y"), dataFim=hoje.strftime("%d/%m/%Y")))
    v = [(x.findtext("DataHora").strip(), float(x.findtext("Nivel")) / 100) for x in ET.fromstring(r.content).iter("DadosHidrometereologicos") if x.findtext("Nivel")]
    if not v: raise ValueError("telemetria da Eclusa sem leituras")
    s = pd.DataFrame(v, columns=["t", "v"]); s["t"] = pd.to_datetime(s.t); s = s.groupby("t").v.median().sort_index().resample("h", label="right", closed="right").median(); s = s[s.index <= pd.Timestamp(datetime.now(TZ).replace(tzinfo=None)) + pd.Timedelta(hours=1)]
    return S.limpar(s, .25, 7)[0].asfreq("h")


def clima_vivo():
    """Passado: ERA5 até ~6 dias atrás e análise/previsão GFS depois. Futuro: rodada GFS mais recente. Open-Meteo, sem chave."""
    la, lo = (",".join(str(PONTOS[p][i]) for p in PONTOS) for i in (0, 1)); hoje = datetime.now(timezone.utc).date(); cm = dict(latitude=la, longitude=lo, timezone="GMT", wind_speed_unit="ms"); sg = [c for c in HORA if "soil" not in c]
    g = baixar("https://api.open-meteo.com/v1/forecast", params=cm | dict(hourly=",".join(sg), models="gfs_seamless", past_days=75, forecast_days=9))
    try: e = baixar("https://archive-api.open-meteo.com/v1/archive", params=cm | dict(hourly=",".join(HORA), start_date=str(hoje - timedelta(days=76)), end_date=str(hoje - timedelta(days=6)))).json(); av = []
    except Exception as ex: e = [None] * len(PONTOS); av = [f"ERA5 indisponível, passado só com GFS: {type(ex).__name__}"]
    o = {}
    for p, a, b in zip(PONTOS, g.json(), e):
        f = lambda j: (lambda d: d.set_index(pd.to_datetime(d.pop("time")) - pd.Timedelta(hours=3)).astype(float))(pd.DataFrame(j["hourly"]))
        d = f(a); d = f(b).combine_first(d) if b else d.assign(soil_moisture_28_to_100cm=np.nan); u, v = uv(d.wind_speed_10m, d.wind_direction_10m)
        o |= {f"chuva_{p}": d.precipitation, f"u_{p}": u, f"v_{p}": v, f"pr_{p}": d.pressure_msl, f"solo_{p}": d.soil_moisture_28_to_100cm.ffill(limit=24 * 10)}
        if p == "pelotas": o |= {"rajada": d.wind_gusts_10m, "temp": d.temperature_2m, "ur": d.relative_humidity_2m, "et0": d.et0_fao_evapotranspiration}
    return pd.DataFrame(o).asfreq("h"), av


def prever_nivel(s, met, M):
    """Mudança de nível em cada horizonte a partir da última leitura válida."""
    from modulo_a_redes import sequencias, HN; from treinar_producao import prever_redes
    s = s[:s.last_valid_index()]; t = s.index[-1]; X = tabela(s, met.loc[:t]).iloc[[-1]]; F = met[FUT].reindex(pd.date_range(t + pd.Timedelta(hours=1), periods=168, freq="h")).values.astype("float32")[None]; o = {}
    P_, F_ = sequencias(dict(s=s, t=X.index, X=X, F=F), met); rd = dict(zip(HN, prever_redes(M, P_, F_, X[M["colunas_rede"]].values.astype("float32"))[0]))
    for h in M["horizontes"]:
        m, e = M["modelos"][h], M["escolhas"][h]; Z = xh(dict(X=X, F=F), h)[m["c"]]; v = dict(ridge=m["r"].predict(Z)[0], hgb=np.mean([k.predict(Z)[0] for k in m["m"]]), rede=rd.get(h)); b = e.get("vies", 0.); c = e.get("encolhe", 1.) * np.mean([v[k] for k in e["mistura"]]) + b  # receita v2: sem encolher nem corrigir viés
        lo, hi = min(m["q"][.05].predict(Z)[0] + b, c) - e["cqr"], max(m["q"][.95].predict(Z)[0] + b, c) + e["cqr"]; o[h] = dict(centro=float(c), lo=float(lo), hi=float(hi), resid=escala(np.asarray(e["resid"]), lo - c, hi - c))
    return t, float(s.iloc[-1]), o, F


def escala(r, lo, hi):
    """Estica os resíduos históricos para casar com o intervalo conformal da situação atual (mantém a forma, ajusta a dispersão)."""
    r = r - np.median(r); a, b = np.quantile(r, [.05, .95]); return np.where(r < 0, r * max(lo / a, .2), r * max(hi / b, .2))


def chuva24(F, h): c = np.nan_to_num(F[0, :h, FUT.index("chuva_pelotas")]); k = min(24, h); return float(np.convolve(c, np.ones(k), "valid").max())


def agua_int(pk, cen, agua, frac=.5):
    k = pk["comp"] > 0
    if cen != "B": return np.full(len(pk["comp"]), agua, "float32")
    b = pk["fundo"][pk["comp"]]; return np.where(k, np.minimum(b + frac * np.maximum(agua - b, 0), agua), agua)


def rodar(nivel, regua, nv, F, est, n=4000, semente=0, log=print):
    P = Pacote(); ca = P.casas(); w = P.casa_n; rng = np.random.default_rng(semente); cap = est["bombas_fracao_disponivel"]; hs = [0] + list(nv); out, bair = [], []; inf, ik = P.infra()
    for h in hs:
        q = nv.get(h); a = np.full(n, nivel) if h == 0 else amostras_nivel(nivel, q["resid"], q["centro"], n, rng); c = 0. if h == 0 else chuva24(F, h); d = dict(h=h, nivel=dict(zip(("p05", "p50", "p95"), np.quantile(a, [.05, .5, .95]).round(3).tolist())), prob_acima_atencao=float((a >= ATENCAO).mean()), chuva_prevista_24h_mm=round(c, 1), cenarios={})
        for k in "ABCDEF":
            if k in "EF" and c <= 0: ch = None
            else: ch = (c, 0.) if k in "EF" else ((c, cap) if cap is not None and c > 0 else None)
            S_, p = monte_carlo(ca, w, P.cal, a, k, rng, DESLOC[regua], ch); b = np.bincount(np.where(P.casa_mr < 0, len(P.mr), P.casa_mr), weights=w * p, minlength=len(P.mr) + 1); tm = float(np.median(a) + np.mean(DESLOC[regua])); pi = prob(ik, P.cal, tm, k, *(ch or (0, 1)))
            d["cenarios"][k] = dict(nome=CENARIOS[k], domicilios=dict(zip(("p05", "p50", "p95"), np.quantile(S_, [.05, .5, .95]).round().astype(int).tolist())), esperado=int(round((w * p).sum())), infraestrutura_prob_50=inf[pi >= .5].groupby("tipo").size().astype(int).to_dict())
            for i, m in enumerate(P.mr): bair.append(dict(horizonte_h=h, cenario=k, codigo=m["codigo"], microrregiao=m["nome"], macrorregiao=m["macro"], domicilios=int(w[P.casa_mr == i].sum()), domicilios_esperados=round(float(b[i]), 1), prob_media=round(float(b[i] / max(w[P.casa_mr == i].sum(), 1)), 4)))
        g = d["cenarios"]; d["cenarios"]["G"] = dict(nome=CENARIOS["G"], domicilios=dict(p05=g["A"]["domicilios"]["p05"], p50=None, p95=g["D"]["domicilios"]["p95"]), nota="faixa entre A e D; sem valor central porque o estado é desconhecido"); out.append(d); log("horizonte", h, "h", {k: v["domicilios"]["p50"] for k, v in d["cenarios"].items()})
    return P, out, pd.DataFrame(bair)


def mapas(P, out, regua, hmax=72):
    """GeoTIFF (4 faixas = cenários A a D, horizonte de 72 h) e manchas por classe de profundidade."""
    import rasterio, geopandas as gpd
    from rasterio.features import shapes, sieve
    from shapely.geometry import shape
    pk = P.mapa(); perfil = dict(driver="GTiff", height=P.shape[0], width=P.shape[1], count=4, dtype="uint8", crs=P.crs, transform=P.tr, compress="deflate", nodata=255, tiled=True); dm = np.mean(DESLOC[regua]); o = {x["h"]: x for x in out}; nq = o[hmax]["nivel"]; G = []
    with rasterio.open(RES / "probabilidade_inundacao.tif", "w", **perfil) as a, rasterio.open(RES / "profundidade_estimada.tif", "w", **{**perfil, "dtype": "float32", "nodata": -9999.}) as b:
        for i, k in enumerate("ABCD", 1):
            ts = [nq["p05"] + min(DESLOC[regua]), nq["p50"] + dm, nq["p95"] + max(DESLOC[regua])]; p = np.average([prob(pk, P.cal, t, k) for t in ts], axis=0, weights=[.25, .5, .25]); r = np.full(P.shape, 255, "uint8"); r.ravel()[P.pix] = np.round(p * 100).astype("uint8"); a.write(r, i)
            f = np.where(prob(pk, P.cal, ts[1], k) >= .5, np.maximum(agua_int(pk, k, ts[1]) - pk["cota"], 0), 0); r = np.full(P.shape, -9999., "float32"); r.ravel()[P.pix] = f; b.write(r, i)
            for t, x in ((a, "probabilidade %"), (b, "profundidade m")): t.set_band_description(i, f"cenario {k}: {CENARIOS[k]} ({x}, {hmax} h, condicional)")
        for t in (a, b): t.update_tags(ROTULO="EXPERIMENTAL. Condicional ao cenário. Não é alerta oficial.", NIVEL=str(nq))
    for h in (0, 24, 48, 72):
        for k in "ABCD":
            G += poligonos(P, pk, o[h]["nivel"]["p50"] + dm, k, dict(horizonte_h=h, cenario=k, nome_cenario=CENARIOS[k], nivel_regua_m=o[h]["nivel"]["p50"], rotulo="simulação condicional experimental"))
    g = gpd.GeoDataFrame(G, geometry="geometry", crs=P.crs) if G else gpd.GeoDataFrame(dict(geometry=[]), crs=P.crs); g["geometry"] = g.geometry.simplify(10) if len(g) else g.geometry; g.to_crs(4326).to_file(RES / "mancha_inundacao.geojson", driver="GeoJSON", COORDINATE_PRECISION=5); return g


def poligonos(P, pk, agua, cen, props):
    from rasterio.features import shapes, sieve
    from shapely.geometry import shape
    from shapely import union_all
    f = np.where(prob(pk, P.cal, agua, cen) >= .5, np.maximum(agua_int(pk, cen, agua) - pk["cota"], .01), 0); z = np.zeros(P.shape, "uint8"); z.ravel()[P.pix] = np.digitize(f, [1e-6, .5, 1, 2]); z = sieve(z, 12); o = []
    for c, (_, _, n) in enumerate(CLASSES, 1):
        s = [shape(g) for g, v in shapes(z, mask=z == c, transform=P.tr)]
        if s: u = union_all(s); o.append({**props, "profundidade": n, "area_km2": round(u.area / 1e6, 3), "geometry": u})
    return o


def main(argv=None):
    a = argparse.ArgumentParser(); a.add_argument("--nivel", type=float); a.add_argument("--regua", choices=list(DESLOC), default="eclusa"); a.add_argument("--fonte"); a.add_argument("--medido-em", help="horário da leitura informada, com fuso"); a.add_argument("--idade-max", type=float, default=12, help="telemetria mais velha que isto (h) conta como falha de aquisição"); a.add_argument("--sem-mapas", action="store_true"); a = a.parse_args(argv); t0 = time.time(); RES.mkdir(exist_ok=True); av = []
    if a.nivel is not None and not a.fonte: raise SystemExit("Leitura manual exige --fonte (quem informou).")
    if a.nivel is not None and not -1 < a.nivel < 5: raise SystemExit("Nível fora da faixa física (-1 a 5 m).")
    at = MODELOS / "ativo.json"; M = joblib.load(MODELOS / (json.loads(at.read_text())["arquivo"] if at.exists() else "nivel_canal_v2.joblib")); medido = datetime.fromisoformat(a.medido_em) if a.medido_em else datetime.now(TZ)
    if medido.tzinfo is None: raise SystemExit("--medido-em precisa do fuso (ex.: 2026-12-12T21:00-03:00).")
    with etapa("meteorologia"): met, x = clima_vivo(); av += x
    try: s = eclusa_viva(); guardar_leituras(s)
    except Exception as e:
        if a.nivel is None:
            with etapa("aquisicao"): raise
        av.append("telemetria indisponível: previsão só com a leitura informada, sem tendência recente"); s = pd.Series([a.nivel], index=[pd.Timestamp(datetime.now(TZ).replace(tzinfo=None)).floor("h")])
    if a.nivel is None and (velha := horas_desde(s.last_valid_index())) > a.idade_max:
        with etapa("aquisicao"): raise ValueError(f"a última leitura da Eclusa tem {velha:.0f} h (limite {a.idade_max:.0f} h)")
    with etapa("inferencia"): return concluir(a, av, M, met, s, medido, t0)


def horas_desde(t): return (pd.Timestamp(datetime.now(TZ).replace(tzinfo=None)) - t) / pd.Timedelta("1h")


def guardar_leituras(s):
    """Série horária da Eclusa (mediana da hora, sem valores removidos pela limpeza), para o histórico do painel."""
    (RES / "leituras_ana.json").write_text(json.dumps(dict(estacao="88690050", referencia="eclusa", fonte="ANA, telemetria 88690050", qualidade="bruta", recebida_em=datetime.now(TZ).isoformat(timespec="seconds"), leituras=[[t.replace(tzinfo=TZ).isoformat(), round(float(v), 3)] for t, v in s.dropna().items() if t <= pd.Timestamp(datetime.now(TZ).replace(tzinfo=None))])))


def concluir(a, av, M, met, s, medido, t0):
    t, n0, nv, F = prever_nivel(s, met, M); idade = horas_desde(t); nivel = a.nivel if a.nivel is not None else n0
    if idade > 6: av.append(f"última leitura da telemetria tem {idade:.0f} h")
    if a.nivel is not None and a.regua != "eclusa": av.append("a MUDANÇA de nível é prevista na Eclusa e aplicada à régua informada")
    est = estado.ler(); av += est["avisos"]; P, out, b = rodar(nivel, a.regua, nv, F, est); conf = json.loads((V2 / "config/horizontes.json").read_text()); val = {int(k): v for k, v in conf["horizontes"].items()}
    for d in out: d["situacao"] = "leitura atual" if d["h"] == 0 else val[d["h"]]
    h_at = [d["h"] for d in out if d["prob_acima_atencao"] >= .5]; pub = datetime.now(TZ).isoformat(timespec="seconds")
    doc = dict(versao=VERSAO, rotulo="EXPERIMENTAL: apoio à decisão, não é alerta oficial", gerado_em=pub, modelo_nivel=M["mistura"], leitura=dict(nivel_m=round(nivel, 3), regua=a.regua, hora=str(t) if a.nivel is None else medido.isoformat(timespec="seconds"), fonte=a.fonte or "ANA, telemetria 88690050", idade_h=round(idade, 1) if a.nivel is None else round((datetime.now(TZ) - medido).total_seconds() / 3600, 1)), cota_atencao_m=ATENCAO, primeiro_horizonte_com_50pct_de_atencao_h=min(h_at) if h_at else None, primeiro_horizonte_em_que_o_limite_alto_atinge_atencao_h=min([d["h"] for d in out if d["nivel"]["p95"] >= ATENCAO], default=None), estado_protecao=est, cenario_informado=est["cenario"], horizontes=out, avisos=av,
        limites=["Para decidir, olhe o limite alto (p95), não o valor central: nos testes o central avisou só 15% a 25% das passagens de 2,10 m com 24 h de antecedência; o limite alto avisou todas, com alarmes falsos.", "Em subidas rápidas o modelo atrasa: o nível medido ficou acima do intervalo na maior parte das horas com subida de 20 cm ou mais.", "Números são CONDICIONAIS a cada cenário. Não existe probabilidade de falha de dique neste modelo.", "A curva de alagamento foi calibrada em um único evento com rótulo por domicílio (maio/2024).", "Não inclui alagamento por chuva fora dos compartimentos: em 2024, cerca de 5,7% das casas sem ligação com o nível também foram cadastradas.", "Cenários E e F (chuva acumulada) não foram validados e tendem a superestimar: toda a água vai para a parte baixa do compartimento.", "Capacidade das bombas: soma publicada pela imprensa, sem confirmação do SANEP."])
    (RES / "previsao_enchentes.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1)); b.to_csv(RES / "risco_por_bairro.csv", index=False)
    (RES / "cenarios_diques.json").write_text(json.dumps(dict(rotulo=doc["rotulo"], gerado_em=pub, estado_informado=est, definicoes=CENARIOS, probabilidade_dos_cenarios=None, motivo="Sem dados de engenharia não há probabilidade calibrada de cada estado; os cenários ficam separados.", por_horizonte={d["h"]: {k: v["domicilios"] for k, v in d["cenarios"].items()} for d in out}), ensure_ascii=False, indent=1))
    if not a.sem_mapas: mapas(P, out, a.regua)
    print("avisos:", av); print("tempo", round(time.time() - t0, 1), "s"); return doc


if __name__ == "__main__": main()
