"""
Pelotas - motor de risco com dados reais (HACKAPEL 2026)

Duas partes:
  1. ENCHENTE  - motor de cenarios: nivel do Canal Sao Goncalo (regua) -> mancha
                 alagada no MDT -> profundidade -> domicilios afetados por bairro.
                 O deslocamento entre a regua e o MDT e calibrado com o mapa real
                 das areas alagadas em maio/2024 (pico de 3,12 m na regua).
  2. TEMPO SEVERO - previsao real (Open-Meteo, 7 dias) para chuva forte, ventania,
                 tempestade/trovoada, granizo, calor e frio. Modelos PyTorch
                 "perfect prog": aprendem com ERA5 (2000-2021) a probabilidade de o
                 aeroporto de Pelotas (SBPK) OBSERVAR trovoada ou rajada forte, e
                 depois recebem a previsao numerica de cada dia.

Fontes (baixadas por baixar_tudo(), com cache em dados/real):
  - Open-Meteo Archive (ERA5) ......... historico diario e horario
  - Open-Meteo Forecast ............... previsao horaria 7 dias
  - Iowa Environmental Mesonet (IEM) .. METAR do aeroporto SBPK (trovoada, granizo, rajada)
  - MDT 50 cm da Prefeitura, mapa de alagados 2024 e CNEFE/IBGE (pasta da organizacao)
"""
from __future__ import annotations

import io
import json
import time
import zipfile
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

TZ = ZoneInfo("America/Sao_Paulo")
LAT, LON = -31.77, -52.34          # centro de Pelotas
REGUA_PICO_2024 = 3.12             # m, Canal Sao Goncalo, 27/05/2024 (Prefeitura)

# Limiares de alerta. Base: criterios de aviso do INMET (perigo potencial / perigo /
# grande perigo) adaptados a escala diaria.
LIMIARES = {
    "chuva_mm":      [(30, "amarelo"), (50, "laranja"), (100, "vermelho")],   # acumulado do dia
    "chuva_h_mm":    [(20, "amarelo"), (30, "laranja"), (50, "vermelho")],    # maximo em 1 h
    "rajada_kmh":    [(50, "amarelo"), (70, "laranja"), (90, "vermelho")],
    "max_c":         [(33, "amarelo"), (36, "laranja"), (39, "vermelho")],
    "min_c":         [(5, "amarelo"), (2, "laranja"), (0, "vermelho")],         # abaixo de
}
NIVEIS = ["verde", "amarelo", "laranja", "vermelho"]


# =============================================================== downloads
def _get_json(url, params, tentativas=5):
    import requests
    for i in range(tentativas):
        try:
            r = requests.get(url, params=params, timeout=120)
            if r.status_code == 400:          # variavel invalida etc: nao adianta repetir
                raise ValueError(r.json().get("reason", r.text[:200]))
            if r.status_code == 429:          # limite do Open-Meteo: espera o minuto virar
                espera = 65 * (i + 1)
                print(f"  limite de requisicoes atingido; esperando {espera} s...")
                time.sleep(espera)
                continue
            r.raise_for_status()
            return r.json()
        except ValueError:
            raise
        except Exception as e:                # rede instavel: tenta de novo
            if i == tentativas - 1:
                raise
            print("  tentativa", i + 1, "falhou:", e)
            time.sleep(5 * (i + 1))
    raise RuntimeError("Open-Meteo continua limitando; rode a celula de novo mais tarde (o que ja baixou fica salvo).")


DIARIO = ["precipitation_sum", "rain_sum", "wind_gusts_10m_max", "wind_speed_10m_max",
          "temperature_2m_max", "temperature_2m_min", "weather_code"]
HORARIO = ["precipitation", "wind_gusts_10m", "temperature_2m", "weather_code", "cape"]


def baixar_historico(pasta: Path, inicio="2000-01-01"):
    """ERA5 via Open-Meteo: diario + horario (para chuva maxima em 1 h e CAPE)."""
    fim = (datetime.now(TZ).date() - timedelta(days=2)).isoformat()
    base = dict(latitude=LAT, longitude=LON, start_date=inicio, end_date=fim, timezone="America/Sao_Paulo")
    url = "https://archive-api.open-meteo.com/v1/archive"
    fd = pasta / "era5_diario.json"
    recente = fd.exists() and (time.time() - fd.stat().st_mtime) < 12 * 3600
    if not recente:
        print(f"ERA5 diario {inicio} -> {fim}")
        d = _get_json(url, dict(base, daily=",".join(DIARIO)))
        fd.write_text(json.dumps(d))
    else:
        print("ERA5 diario: ja baixado nas ultimas 12 h")
    # Horario: um arquivo por ano. Anos completos ficam salvos e nao sao baixados de novo,
    # entao se o Open-Meteo limitar, e so rodar de novo que continua de onde parou.
    pasta_h = pasta / "era5_horario"
    pasta_h.mkdir(exist_ok=True)
    for ano in range(int(inicio[:4]), int(fim[:4]) + 1):
        arq = pasta_h / f"{ano}.csv.gz"
        ano_atual = ano == int(fim[:4])
        if arq.exists() and (not ano_atual or (time.time() - arq.stat().st_mtime) < 12 * 3600):
            continue
        a, b = f"{ano}-01-01", min(f"{ano}-12-31", fim)
        print(f"ERA5 horario {ano}")
        try:
            h = _get_json(url, dict(base, start_date=a, end_date=b, hourly=",".join(HORARIO)))
        except ValueError as e:               # se alguma variavel nao existir no arquivo, segue sem ela
            print("  aviso:", e, "- repetindo sem cape")
            h = _get_json(url, dict(base, start_date=a, end_date=b,
                                    hourly=",".join(v for v in HORARIO if v != "cape")))
        pd.DataFrame(h["hourly"]).to_csv(arq, index=False)
        time.sleep(2)                         # gentileza com a API gratuita


def baixar_previsao(pasta: Path, dias=7):
    print(f"Previsao Open-Meteo {dias} dias")
    p = _get_json("https://api.open-meteo.com/v1/forecast", dict(
        latitude=LAT, longitude=LON, timezone="America/Sao_Paulo", past_days=6, forecast_days=dias,
        hourly=",".join(HORARIO + ["precipitation_probability"])))
    hoje = datetime.now(TZ).date().isoformat()
    if p["hourly"]["time"][144][:10] != hoje or len(p["hourly"]["time"]) != 24*(dias+6):
        raise ValueError("Previsao incompleta ou de outro dia; cache anterior mantido.")
    p["baixado_em"] = datetime.now(TZ).isoformat(timespec="minutes")
    (pasta / "previsao.json").write_text(json.dumps(p))


def baixar_sbpk(pasta: Path, inicio="2000-01-01"):
    """METAR do aeroporto de Pelotas (IEM). Incremental: so baixa o que falta."""
    arq = pasta / "sbpk.csv"
    antigo = pd.read_csv(arq, low_memory=False) if arq.exists() else None
    if antigo is not None and len(antigo):
        inicio = (pd.to_datetime(antigo.valid.iloc[-1]) - timedelta(days=1)).date().isoformat()
    a, b = date.fromisoformat(inicio), datetime.now(TZ).date() + timedelta(days=1)
    print(f"METAR SBPK {a} -> {b}")
    params = [("station", "SBPK"), *[("data", v) for v in
              ["tmpc", "dwpc", "drct", "alti", "sknt", "gust", "wxcodes", "metar"]],
              ("year1", a.year), ("month1", a.month), ("day1", a.day),
              ("year2", b.year), ("month2", b.month), ("day2", b.day),
              ("tz", "Etc/UTC"), ("format", "onlycomma"), ("latlon", "no"),
              ("missing", "M"), ("trace", "T"), ("direct", "no"),
              ("report_type", "3"), ("report_type", "4")]
    import requests
    r = requests.get("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py", params=params, timeout=300)
    r.raise_for_status()
    novo = pd.read_csv(io.StringIO(r.text), low_memory=False)
    if not {"valid", "wxcodes", "gust"} <= set(novo.columns):
        raise ValueError("Resposta do IEM sem as colunas esperadas: " + r.text[:200])
    tudo = novo if antigo is None else pd.concat([antigo, novo], ignore_index=True)
    tudo = tudo.drop_duplicates(subset=["valid", "metar"]).sort_values("valid")
    tudo.to_csv(arq, index=False)


def baixar_tudo(pasta: Path, cache_antigo: Path | None = None, historico=True, metar=True, previsao=True):
    """Baixa tudo; se uma fonte falhar, mantem o cache e avisa (o notebook continua rodando)."""
    pasta.mkdir(parents=True, exist_ok=True)
    if cache_antigo is not None:              # aproveita o que a equipe ja baixou
        for nome in ["sbpk.csv", "previsao.json"]:
            if not (pasta / nome).exists() and (cache_antigo / nome).exists():
                (pasta / nome).write_bytes((cache_antigo / nome).read_bytes())
    tarefas = [(historico, baixar_historico), (metar, baixar_sbpk), (previsao, baixar_previsao)]
    for fazer, f in tarefas:
        if not fazer:
            continue
        try:
            f(pasta)
        except Exception as e:
            print(f"!! {f.__name__} falhou ({e}). Usando o cache, se existir.")


# =============================================================== leitura
def ler_historico(pasta: Path, cache_antigo: Path | None = None) -> pd.DataFrame:
    """Tabela diaria: ERA5 (diario + agregados horarios) + observacoes SBPK."""
    nomes = dict(time="data", precipitation_sum="chuva_mm", rain_sum="chuva_liq_mm",
                 wind_gusts_10m_max="rajada_kmh", wind_speed_10m_max="vento_kmh",
                 temperature_2m_max="max_c", temperature_2m_min="min_c", weather_code="codigo_dia")
    f = pasta / "era5_diario.json"
    if not f.exists() and cache_antigo is not None:
        f = cache_antigo / "era5.json"
        print("Historico ERA5 novo nao encontrado: usando", f)
    d = pd.DataFrame(json.loads(f.read_text())["daily"]).rename(columns=nomes)
    d.index = pd.to_datetime(d.pop("data"))
    anos = sorted((pasta / "era5_horario").glob("*.csv.gz"))
    if anos:
        h = pd.concat([pd.read_csv(f) for f in anos], ignore_index=True)
        d = d.join(agregar_horario(h), how="left")
        print(f"ERA5 horario: {len(anos)} anos ({anos[0].name[:4]}-{anos[-1].name[:4]})")
    else:
        print("ERA5 horario ainda nao baixado: modelos sem CAPE e sem horas de trovoada")
    for n in (3, 7, 30):
        d[f"chuva_{n}d_mm"] = d.chuva_mm.rolling(n, min_periods=n).sum()
    sb = pasta / "sbpk.csv"
    if not sb.exists() and cache_antigo is not None:
        sb = cache_antigo / "sbpk.csv"
    d = d.join(observacoes_sbpk(sb), how="left")
    return d


def agregar_horario(h: pd.DataFrame) -> pd.DataFrame:
    """Horario -> diario com as mesmas regras para historico e previsao."""
    h = h.copy()
    h["dia"] = pd.to_datetime(h.time.str[:10])
    wc = h.get("weather_code", pd.Series(np.nan, index=h.index))
    h["h_trovoada"] = wc.isin([95, 96, 99])
    h["h_granizo"] = wc.isin([96, 99])
    ag = dict(chuva_h_mm=("precipitation", "max"), horas_chuva=("precipitation", lambda s: (s >= 0.5).sum()),
              horas_trovoada_nwp=("h_trovoada", "sum"), horas_granizo_nwp=("h_granizo", "sum"))
    if "cape" in h:
        ag["cape_max"] = ("cape", "max")
    return h.groupby("dia").agg(**ag)


def observacoes_sbpk(arq: Path) -> pd.DataFrame:
    m = pd.read_csv(arq, na_values=["M"], low_memory=False)
    m["hora"] = pd.to_datetime(m.valid, utc=True).dt.tz_convert(TZ)
    m["data"] = m.hora.dt.tz_localize(None).dt.normalize()
    wx = m.wxcodes.fillna("")
    m["ts"] = wx.str.contains("TS")
    m["gr"] = wx.str.contains("GR|GS")
    m["rajada_obs_kmh"] = pd.to_numeric(m.gust, errors="coerce") * 1.852
    o = m.groupby("data").agg(boletins=("hora", lambda s:s.dt.hour.nunique()), trovoada_obs=("ts", "max"),
                              granizo_obs=("gr", "max"), rajada_obs_kmh=("rajada_obs_kmh", "max"))
    # Rajada ausente permanece desconhecida.   # sem rajada reportada = sem rajada relevante
    return o


def ler_previsao(pasta: Path) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    p = json.loads((pasta / "previsao.json").read_text())
    h = pd.DataFrame(p["hourly"])
    d = h.assign(dia=pd.to_datetime(h.time.str[:10])).groupby("dia").agg(
        chuva_mm=("precipitation", "sum"), rajada_kmh=("wind_gusts_10m", "max"),
        max_c=("temperature_2m", "max"), min_c=("temperature_2m", "min"))
    d = d.join(agregar_horario(h))
    if "precipitation_probability" in h:
        d["prob_chuva_pct"] = h.assign(dia=pd.to_datetime(h.time.str[:10])).groupby("dia").precipitation_probability.max()
    quando = p.get("baixado_em", "horario de download nao registrado")
    return d, h, quando


# =============================================================== ENCHENTE
def ler_mdt(mdt: Path | None, res: float, terreno_30m: Path | None = None):
    """MDT reamostrado para `res` metros (media). Usa a piramide .ovr, entao e rapido."""
    import rasterio
    from rasterio.enums import Resampling
    if mdt is not None and Path(mdt).exists():
        with rasterio.open(mdt) as s:
            f = res / abs(s.transform.a)
            h, w = int(s.height / f), int(s.width / f)
            z = s.read(1, out_shape=(h, w), resampling=Resampling.average, masked=True)
            tr = s.transform * s.transform.scale(s.width / w, s.height / h)
            crs = s.crs
        z = z.astype("float32").filled(np.nan)
    else:
        print("MDT original nao encontrado: usando", terreno_30m)
        with rasterio.open(terreno_30m) as s:
            z, tr, crs = s.read(1).astype("float32"), s.transform, s.crs
    z[(z <= 0) | ~np.isfinite(z)] = np.nan          # 0 = sem dado no mosaico
    return z, tr, crs


def sementes_agua(z: np.ndarray) -> np.ndarray:
    """Pixels validos na borda do MDT: e por onde a agua do canal/lagoa entra."""
    from scipy import ndimage as ndi
    valido = np.isfinite(z)
    fora = ndi.binary_dilation(~valido, iterations=1)
    borda = np.zeros_like(valido)
    borda[[0, -1], :] = True
    borda[:, [0, -1]] = True
    return valido & (fora | borda)


def mancha(z: np.ndarray, cota: float, sementes: np.ndarray, bloqueio: np.ndarray | None = None) -> np.ndarray:
    """Banheira conectada: alaga o que esta abaixo da cota E ligado ao corpo d'agua.
    `bloqueio` (opcional) = area protegida por dique: a agua nao entra nem passa por ela."""
    from scipy import ndimage as ndi
    baixo = np.isfinite(z) & (z < cota)
    if bloqueio is not None:
        baixo &= ~bloqueio
    rot, n = ndi.label(baixo, structure=np.ones((3, 3)))
    if n == 0:
        return baixo
    ids = np.unique(rot[sementes & baixo])
    return np.isin(rot, ids[ids > 0])


def ler_mapa_2024(kmz: Path, crs):
    import geopandas as gpd
    from shapely.geometry import Polygon
    with zipfile.ZipFile(kmz) as zf:
        raiz = ET.fromstring(zf.read("doc.kml"))
    anel = lambda x: [tuple(map(float, t.split(",")[:2])) for t in x.findtext(".//{*}coordinates").split()]
    linhas = []
    for pasta in raiz.findall(".//{*}Folder"):
        for p in pasta.findall(".//{*}Polygon"):
            linhas.append(dict(bairro=pasta.findtext("{*}name"), geometry=Polygon(
                anel(p.find("{*}outerBoundaryIs")), [anel(i) for i in p.findall("{*}innerBoundaryIs")])))
    g = gpd.GeoDataFrame(linhas, crs=4326).to_crs(crs)
    g["geometry"] = g.geometry.make_valid()
    return g


def ler_diques(pasta: Path, crs):
    """Areas baixas oficiais (cota 2 m e 4 m) marcadas como 'Dentro do Dique' ou 'Fora do Dique'
    (KMLs do kit da organizacao: dados/validacao/cota2.kml e cota4.kml)."""
    import geopandas as gpd
    from shapely.geometry import Polygon
    linhas = []
    for arq in sorted(Path(pasta).glob("cota*.kml")):
        for pmk in ET.parse(arq).findall(".//{*}Placemark"):
            local = pmk.findtext('.//{*}SimpleData[@name="Local"]')
            anel = lambda a: [tuple(map(float, t.split(",")[:2])) for t in a.findtext(".//{*}coordinates").split()]
            for p in pmk.findall(".//{*}Polygon"):
                linhas.append(dict(local=local, arquivo=arq.stem, geometry=Polygon(
                    anel(p.find("{*}outerBoundaryIs")), [anel(i) for i in p.findall("{*}innerBoundaryIs")])))
    if not linhas:
        raise FileNotFoundError(f"Nenhum cota*.kml em {pasta}")
    g = gpd.GeoDataFrame(linhas, crs=4326)
    g["geometry"] = g.geometry.make_valid()
    return g.to_crs(crs)


def mascara_dique(diques, shape, tr) -> np.ndarray:
    """Raster True onde a area e protegida pelo dique."""
    from rasterio.features import rasterize
    dentro = diques[diques.local == "Dentro do Dique"].geometry
    return rasterize([(g, 1) for g in dentro], out_shape=shape, transform=tr).astype(bool)


def calibrar(z, tr, mapa, sementes, excluir=("Tres_Vendas",), cotas=np.arange(1.5, 4.51, 0.05)):
    """Acha a cota d'agua (no referencial do MDT) que melhor reproduz o mapa de 2024.
    Tres Vendas fica de fora: ali o alagamento foi pluvial (19 m de altitude), nao da lagoa."""
    from rasterio.features import rasterize
    alvo = rasterize([(g, 1) for g in mapa[~mapa.bairro.isin(excluir)].geometry],
                     out_shape=z.shape, transform=tr).astype(bool)
    valido = np.isfinite(z)
    linhas = []
    for c in cotas:
        m = mancha(z, c, sementes)
        tp = (m & alvo & valido).sum(); fp = (m & ~alvo & valido).sum(); fn = (~m & alvo & valido).sum()
        linhas.append(dict(cota_mdt=round(float(c), 2), iou=tp / max(tp + fp + fn, 1),
                           precisao=tp / max(tp + fp, 1), recall=tp / max(tp + fn, 1),
                           f1=2 * tp / max(2 * tp + fp + fn, 1)))
    t = pd.DataFrame(linhas)
    melhor = t.loc[t.f1.idxmax()]
    return t, float(melhor.cota_mdt), alvo


def ler_domicilios(pasta_dados: Path, crs):
    """CNEFE/IBGE 2022. Usa a planilha completa da cidade se ela estiver em dados/
    (residenciais_totais_Pelotas_IBGE_2022.xlsx); senao, o KML da area alagada de 2024."""
    import geopandas as gpd
    xlsx = list(pasta_dados.rglob("residenciais_totais*.xls*")) + list(pasta_dados.rglob("residenciais_totais*.csv"))
    if xlsx:
        f = xlsx[0]
        df = pd.read_excel(f) if f.suffix.startswith(".xls") else pd.read_csv(f)
        cols = {c.upper(): c for c in df.columns}
        lat, lon = cols.get("LATITUDE"), cols.get("LONGITUDE")
        if lat is None or lon is None:
            raise ValueError(f"{f.name}: nao achei colunas LATITUDE/LONGITUDE em {list(df.columns)[:20]}")
        df = df.rename(columns={lat: "LATITUDE", lon: "LONGITUDE"})
        fonte = f.name + " (cidade inteira)"
    else:
        f = next(pasta_dados.rglob("residencias.kml"))
        linhas = []
        for _, p in ET.iterparse(f):
            if p.tag.endswith("}Placemark"):
                linhas.append({q.get("name"): q.text for q in p.findall(".//{*}SimpleData")})
                p.clear()
        df = pd.DataFrame(linhas)
        fonte = f.name + " (somente area alagada em 2024: cenarios maiores ficam subestimados)"
    df["LATITUDE"] = pd.to_numeric(df.LATITUDE, errors="coerce")
    df["LONGITUDE"] = pd.to_numeric(df.LONGITUDE, errors="coerce")
    df = df.dropna(subset=["LATITUDE", "LONGITUDE"])
    if "COD_ESPECI" in df:
        df["domicilio"] = df.COD_ESPECI.astype(str).str.strip().str.casefold().eq("domicílio particular")
        if 'COD_UNICO_' in df:
            df = df.sort_values("domicilio",ascending=False).drop_duplicates("COD_UNICO_").copy()
    else:
        raise ValueError("Cadastro sem COD_ESPECI")
    df["bairro"] = df.get("DSC_LOCALI", pd.Series("?", index=df.index)).fillna("?").str.title()
    g = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.LONGITUDE, df.LATITUDE), crs=4326).to_crs(crs)
    return g, fonte


def amostrar(raster, tr, pontos):
    from rasterio.transform import rowcol
    r, c = rowcol(tr, pontos.geometry.x.values, pontos.geometry.y.values)
    r, c = np.asarray(r), np.asarray(c)
    ok = (r >= 0) & (r < raster.shape[0]) & (c >= 0) & (c < raster.shape[1])
    v = np.full(len(pontos), np.nan, dtype="float32")
    v[ok] = raster[r[ok], c[ok]]
    return v


def cenarios(z, tr, crs, sementes, deslocamento, niveis_regua, casas, bloqueio=None, rotulo=None):
    """Para cada nivel da regua: area alagada, profundidade e domicilios atingidos.
    bloqueio = mascara_dique(...) simula o dique funcionando; None = sem protecao (dique falhou)."""
    if rotulo is None:
        rotulo = "sem dique" if bloqueio is None else "dique funcionando"
    import geopandas as gpd
    from rasterio.features import shapes
    from shapely.geometry import shape
    resumo, poligonos, por_bairro = [], [], []
    px_km2 = abs(tr.a * tr.e) / 1e6
    for nivel in niveis_regua:
        cota = nivel + deslocamento
        m = mancha(z, cota, sementes, bloqueio)
        prof = np.where(m, cota - z, np.nan)
        casas_prof = amostrar(prof, tr, casas)
        atingida = np.isfinite(casas_prof)
        dom = atingida & casas.domicilio.values
        resumo.append(dict(dique=rotulo, nivel_regua_m=nivel, cota_mdt_m=round(cota, 2), area_km2=round(m.sum() * px_km2, 2),
                           domicilios=int(dom.sum()),
                           domicilios_agua_acima_1m=int((dom & (casas_prof > 1)).sum()),
                           enderecos_total=int(atingida.sum())))
        if dom.any():
            b = casas[dom].assign(prof=casas_prof[dom]).groupby("bairro").agg(
                domicilios=("prof", "size"), prof_media_m=("prof", "mean")).reset_index()
            por_bairro.append(b.assign(dique=rotulo, nivel_regua_m=nivel))
        # poligonos por faixa de profundidade (para o mapa do app)
        faixas = np.digitize(np.nan_to_num(prof, nan=-1), [0, 0.5, 1.0, 2.0]).astype("uint8")
        faixas[~m] = 0
        nomes = {1: "ate 0,5 m", 2: "0,5 a 1 m", 3: "1 a 2 m", 4: "mais de 2 m"}
        for geom, v in shapes(faixas, mask=faixas > 0, transform=tr):
            poligonos.append(dict(dique=rotulo, nivel_regua_m=nivel, profundidade=nomes[int(v)], geometry=shape(geom)))
    pol = gpd.GeoDataFrame(poligonos, crs=crs)
    pol["geometry"] = pol.geometry.simplify(abs(tr.a) * 1.0)
    pol = pol.dissolve(by=["dique", "nivel_regua_m", "profundidade"], as_index=False).to_crs(4326)
    pol.geometry = pol.geometry.make_valid().set_precision(1e-9)
    pb = pd.concat(por_bairro, ignore_index=True) if por_bairro else pd.DataFrame()
    return pd.DataFrame(resumo), pol, pb


# =============================================================== TEMPO SEVERO
PREDITORES = ["chuva_mm", "rajada_kmh", "max_c", "min_c", "amplitude_c", "chuva_h_mm",
              "horas_chuva", "horas_trovoada_nwp", "cape_max", "seno", "cosseno"]


def montar_X(d: pd.DataFrame, colunas: list[str] | None = None) -> pd.DataFrame:
    X = pd.DataFrame(index=d.index)
    for c in PREDITORES:
        if c in d:
            X[c] = d[c]
    X["amplitude_c"] = d.max_c - d.min_c
    X["seno"] = np.sin(d.index.dayofyear * 2 * np.pi / 365.25)
    X["cosseno"] = np.cos(d.index.dayofyear * 2 * np.pi / 365.25)
    for c in ["chuva_mm", "chuva_h_mm", "cape_max"]:
        if c in X:
            X[c] = np.log1p(X[c].clip(lower=0))
    if colunas is not None:
        X = X.reindex(columns=colunas)
    return X


def _rede(n_in):
    import torch.nn as nn
    return nn.Sequential(nn.Linear(n_in, 32), nn.SiLU(), nn.Dropout(0.1),
                         nn.Linear(32, 16), nn.SiLU(), nn.Linear(16, 1))


def treinar_rede(X, y, epocas=60, seed=7):
    import torch
    torch.manual_seed(seed)
    m, s = X.mean(0), X.std(0).clip(min=1e-6)
    xx = torch.tensor((X - m) / s, dtype=torch.float32)
    yy = torch.tensor(y[:, None], dtype=torch.float32)
    net = _rede(X.shape[1])
    opt = torch.optim.AdamW(net.parameters(), lr=3e-3, weight_decay=1e-3)
    for _ in range(epocas):
        net.train()
        for idx in torch.randperm(len(xx)).split(256):
            loss = torch.nn.functional.binary_cross_entropy_with_logits(net(xx[idx]), yy[idx])
            opt.zero_grad(); loss.backward(); opt.step()
    net.eval()
    return dict(net=net, media=m, desvio=s)


def prever_rede(mod, X):
    import torch
    with torch.no_grad():
        z = np.clip((X - mod["media"]) / mod["desvio"], -6, 6)   # previsão fora da faixa do histórico não extrapola sem limite
        return torch.sigmoid(mod["net"](torch.tensor(z, dtype=torch.float32))).numpy().ravel()


def alvos(d: pd.DataFrame) -> dict:
    """Eventos observados no aeroporto (o que a previsao numerica nao diz diretamente)."""
    boa = d.boletins.fillna(0) >= 10                        # dia com cobertura de boletins
    return {
        "Trovoada observada": (d.trovoada_obs.astype(float), boa & (d.index.year >= 2013)),
        "Rajada >= 50 km/h observada": ((d.rajada_obs_kmh >= 50).astype(float), boa & (d.index.year >= 2013)),
    }


def treinar_tempo_severo(d: pd.DataFrame, corte="2022-01-01", pasta_modelos: Path | None = None):
    """Treina ate 2021, testa 2022 em diante. Compara com regressao logistica e climatologia mensal."""
    import torch
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
    X = montar_X(d)
    treino = X.loc[X.index < corte]
    colunas = [c for c in X.columns if treino[c].notna().mean() > 0.9]
    # Variável que não varia no treino não ensina nada e explode na previsão
    # (ex.: o ERA5 nunca tem código de trovoada 95-99, mas a previsão tem).
    constantes = [c for c in colunas if treino[c].std() < 1e-3]
    if constantes:
        print("Sem variação no histórico, fora do modelo:", constantes)
    colunas = [c for c in colunas if c not in constantes]
    X = X[colunas]
    metricas, testes, modelos = [], [], {}
    for nome, (y, ok) in alvos(d).items():
        ok = ok & X.notna().all(axis=1) & y.notna()
        tr, te = ok & (d.index < corte), ok & (d.index >= corte)
        Xtr, Xte, ytr, yte = X[tr].values, X[te].values, y[tr].values, y[te].values
        mod = treinar_rede(Xtr, ytr)
        p = prever_rede(mod, Xte)
        lr = LogisticRegression(max_iter=2000).fit((Xtr - mod["media"]) / mod["desvio"], ytr)
        pl = lr.predict_proba((Xte - mod["media"]) / mod["desvio"])[:, 1]
        clim = pd.Series(ytr, index=d.index[tr]).groupby(d.index[tr].month).mean()
        pc = clim.reindex(d.index[te].month).values
        bs_c = brier_score_loss(yte, pc)
        metricas.append(dict(evento=nome, dias_treino=int(tr.sum()), dias_teste=int(te.sum()),
                             eventos_teste=int(yte.sum()), taxa_base=round(yte.mean(), 3),
                             AP_rede=average_precision_score(yte, p), AP_logistica=average_precision_score(yte, pl),
                             AP_climatologia=average_precision_score(yte, pc), AUC_rede=roc_auc_score(yte, p),
                             Brier_rede=brier_score_loss(yte, p), Brier_clim=bs_c,
                             BSS_vs_clim=1 - brier_score_loss(yte, p) / bs_c))
        testes.append(pd.DataFrame(dict(data=d.index[te], evento=nome, observado=yte, prob_rede=p,
                                        prob_logistica=pl, prob_clim=pc)))
        modelos[nome] = mod
        if pasta_modelos is not None:
            torch.save(dict(pesos=mod["net"].state_dict(), media=mod["media"].tolist(),
                            desvio=mod["desvio"].tolist(), colunas=colunas),
                       pasta_modelos / ("modelo_" + nome.split()[0].lower() + ".pt"))
    return pd.DataFrame(metricas), pd.concat(testes, ignore_index=True), modelos, colunas


def _nivel(valor, faixas, abaixo=False):
    n = "verde"
    for lim, cor in faixas:
        if (valor <= lim) if abaixo else (valor >= lim):
            n = cor
    return n


def _pior(*niveis):
    return max(niveis, key=NIVEIS.index)


def alertas(prev: pd.DataFrame, d_hist: pd.DataFrame, modelos: dict, colunas: list[str]) -> pd.DataFrame:
    """Uma linha por dia e por ameaca, com nivel, valor previsto e explicacao curta."""
    X = montar_X(prev, colunas)
    # Se a previsao nao trouxer alguma coluna usada no treino, usa a mediana historica (e avisa).
    faltam = [c for c in colunas if X[c].isna().all()]
    if faltam:
        print("Aviso: previsao sem", faltam, "- usando mediana historica")
        X[faltam] = montar_X(d_hist, colunas)[faltam].median().values
    probs = {nome: prever_rede(m, X.values) for nome, m in modelos.items()}
    # acumulados para risco de cheia: junta os ultimos 30 dias do historico com a previsao
    hist = d_hist.chuva_mm.dropna()
    if len(hist) and (prev.index[0] - hist.index[-1]).days <= 4:
        serie = pd.concat([hist.iloc[-30:], prev.chuva_mm])
    else:                                   # historico desatualizado: soma so a previsao
        print("Aviso: historico termina em", hist.index[-1].date() if len(hist) else "?",
              "- acumulado de 7 dias usa so a previsao. Rode com ATUALIZAR=True.")
        serie = prev.chuva_mm.copy()
    serie = serie[~serie.index.duplicated(keep="last")]
    acum7 = serie.sort_index().asfreq("D").rolling(7, min_periods=7).sum()
    p95_7d = d_hist.chuva_7d_mm.quantile(0.95)
    linhas = []
    for i, (dia, r) in enumerate(prev.iterrows()):
        def add(ameaca, nivel, valor, detalhe):
            linhas.append(dict(dia=dia.date().isoformat(), ameaca=ameaca, nivel=nivel, valor=valor, detalhe=detalhe))
        n = _pior(_nivel(r.chuva_mm, LIMIARES["chuva_mm"]), _nivel(r.chuva_h_mm, LIMIARES["chuva_h_mm"]))
        add("Chuva forte", n, round(r.chuva_mm, 1), f"{r.chuva_mm:.0f} mm no dia, pico de {r.chuva_h_mm:.0f} mm/h")
        pr = probs.get("Rajada >= 50 km/h observada", np.zeros(len(prev)))[i]
        n = _nivel(r.rajada_kmh, LIMIARES["rajada_kmh"])
        if n == "verde" and pr >= 0.5:
            n = "amarelo"
        add("Ventania", n, round(r.rajada_kmh, 0),
            f"rajada prevista {r.rajada_kmh:.0f} km/h; escore experimental para relato de rajada ≥ 50 km/h: {pr:.0%}")
        pt = probs.get("Trovoada observada", np.zeros(len(prev)))[i]
        cape = r.get("cape_max", np.nan)
        n = "verde"
        if pt >= 0.3 or r.horas_trovoada_nwp >= 1:
            n = "amarelo"
        if pt >= 0.6 or (r.horas_trovoada_nwp >= 3 and cape >= 1000):
            n = "laranja"
        if r.horas_trovoada_nwp >= 3 and cape >= 2500 and r.rajada_kmh >= 70:
            n = "vermelho"
        add("Tempestade / raios", n, round(pt, 2),
            f"escore experimental para relato de trovoada {pt:.0%}; {int(r.horas_trovoada_nwp)} h com codigo de trovoada; CAPE max {cape:.0f} J/kg")
        n = "verde"
        if r.horas_granizo_nwp >= 1:
            n = "laranja" if cape >= 1500 else "amarelo"
        elif r.horas_trovoada_nwp >= 1 and cape >= 2000:
            n = "amarelo"
        add("Granizo", n, int(r.horas_granizo_nwp),
            f"{int(r.horas_granizo_nwp)} h com codigo de granizo (96/99) e CAPE max {cape:.0f} J/kg")
        add("Calor", _nivel(r.max_c, LIMIARES["max_c"]), round(r.max_c, 1), f"maxima {r.max_c:.0f} C")
        add("Frio", _nivel(r.min_c, LIMIARES["min_c"], abaixo=True), round(r.min_c, 1), f"minima {r.min_c:.0f} C")
        a7 = acum7.loc[dia]
        if pd.isna(a7):
            add("Acumulado de chuva (cheias)", "incompleto", None, "Faltam dias consecutivos para somar 7 dias.")
            continue
        n = "verde" if a7 < p95_7d else ("amarelo" if a7 < 1.5 * p95_7d else "laranja")
        add("Acumulado de chuva (cheias)", n, round(a7, 0),
            f"{a7:.0f} mm em 7 dias (95% dos periodos historicos ficam abaixo de {p95_7d:.0f} mm)")
    return pd.DataFrame(linhas)
