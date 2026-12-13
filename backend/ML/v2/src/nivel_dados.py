"""Módulo A, dados: tabelas horária (canal) e diária (lagoa) sem vazamento. Tudo em hora local (UTC-3)."""
from comum import *
import series as S
H = [1, 3, 6, 12, 24, 48, 72, 168]
PTS = ["pelotas", "patos_sul", "patos_norte", "oceano", "mirim", "piratini", "camaqua", "jacui", "taquari"]
BACIAS = ["pelotas", "piratini", "mirim", "camaqua", "jacui", "taquari"]


def uv(v, d):
    """Tensão do vento (|v|v): componente para leste e para norte. d = direção DE ONDE sopra."""
    r = np.deg2rad(d); return -v * v * np.sin(r), -v * v * np.cos(r)


def era5():
    f = PROC / "era5.parquet"
    if f.exists(): return pd.read_parquet(f)
    o = {}
    for p in PTS:
        d = pd.concat([pd.read_csv(x) for x in sorted((BRUTO / "meteo").glob(f"era5_{p}_*.csv.gz"))])
        d.index = pd.to_datetime(d.pop("time")) - pd.Timedelta(hours=3); d = d[~d.index.duplicated()].sort_index()
        u, v = uv(d.wind_speed_10m, d.wind_direction_10m)
        o |= {f"chuva_{p}": d.precipitation, f"u_{p}": u, f"v_{p}": v, f"pr_{p}": d.pressure_msl, f"solo_{p}": d.soil_moisture_28_to_100cm}
        if p == "pelotas": o |= {"rajada": d.wind_gusts_10m, "temp": d.temperature_2m, "ur": d.relative_humidity_2m, "et0": d.et0_fao_evapotranspiration}
    o = pd.DataFrame(o).asfreq("h"); o.to_parquet(f); return o


def previsto():
    """Previsões arquivadas: dict N -> tabela com o valor que a rodada de N dias antes dava para cada hora."""
    o = {n: {} for n in (1, 2, 3, 5, 7)}
    for p in PTS:
        d = pd.concat([pd.read_csv(x) for x in sorted((BRUTO / "gfs").glob(f"prev_{p}_*.csv.gz"))])
        d.index = pd.to_datetime(d.pop("time")) - pd.Timedelta(hours=3); d = d[~d.index.duplicated()].sort_index()
        for n in o:
            u, v = uv(d[f"wind_speed_10m_previous_day{n}"], d[f"wind_direction_10m_previous_day{n}"])
            o[n] |= {f"chuva_{p}": d[f"precipitation_previous_day{n}"], f"u_{p}": u, f"v_{p}": v, f"pr_{p}": d[f"pressure_msl_previous_day{n}"]}
    return {n: pd.DataFrame(x).asfreq("h") for n, x in o.items()}


def niveis():
    """Réguas horárias. Eclusa: sensor com falha grave de abr/2022 a 2023 (saltos de metros): período excluído."""
    e, _ = S.telemetria("88690050"); p, _ = S.telemetria("88810100")
    e = e[(e.index < "2022-03-15") | (e.index >= "2025-01-01")]
    return dict(eclusa=e.asfreq("h"), porto=p.asfreq("h"))


FUT = [f"{v}_{p}" for p in ("patos_sul", "oceano", "pelotas") for v in "uv"] + ["pr_oceano"] + [f"chuva_{b}" for b in ("pelotas", "piratini", "mirim")]


def futuro_seq(t, fonte, met, prev):
    """(len(t), 168, len(FUT)): condições em t+1..t+168. fonte: 'era5' (perfeito) ou 'gfs' (previsão arquivada: antecedência >= real)."""
    out = np.full((len(t), 168, len(FUT)), np.nan, "float32")
    base = {n: (met if fonte == "era5" else prev[n])[FUT] for n in (1, 2, 3, 5, 7)}
    i0 = base[1].index[0]; pos = ((t - i0) / pd.Timedelta("1h")).astype(int).values
    arr = {n: b.values.astype("float32") for n, b in base.items()}
    for l in range(1, 169):
        d = -(-l // 24); n = d if d in (1, 2, 3, 5, 7) else (5 if d == 4 else 7)
        k = pos + l; ok = (k >= 0) & (k < len(arr[n])); out[ok, l - 1] = arr[n][k[ok]]
    return out


def tabela(nivel, met):
    """Variáveis conhecidas em t. Lacunas de até 3 h usam o último valor passado; o resto fica ausente."""
    s = nivel.ffill(limit=3); X = pd.DataFrame(index=s.index); X["n0"] = s
    for k in (1, 3, 6, 12, 24, 48, 72, 168): X[f"d{k}"] = s - s.shift(k)
    for k in (24, 168): X[f"m{k}"] = s - s.rolling(k, min_periods=k // 2).mean()
    m = met.reindex(pd.date_range(s.index[0] - pd.Timedelta(days=35), s.index[-1], freq="h"))
    for p in ("patos_sul", "patos_norte", "oceano", "pelotas"):
        for c in "uv":
            for k in (3, 12, 24, 72): X[f"{c}_{p}_{k}h"] = m[f"{c}_{p}"].rolling(k).mean()
    for k in (1, 3, 6, 12, 24, 72): X[f"ch_pelotas_{k}h"] = m.chuva_pelotas.rolling(k).sum()
    for b in BACIAS:
        for k in ((7, 15, 30) if b == "pelotas" else (1, 3, 7, 15, 30)): X[f"ch_{b}_{k}d"] = m[f"chuva_{b}"].rolling(24 * k).sum()
    X["ch_max24"] = m.chuva_pelotas.rolling(24).max(); X["pr"] = m.pr_oceano; X["dpr24"] = m.pr_oceano.diff(24); X["rajada24"] = m.rajada.rolling(24).max()
    X["temp24"] = m.temp.rolling(24).mean(); X["ur24"] = m.ur.rolling(24).mean(); X["et0_7d"] = m.et0.rolling(168).sum()
    for b in ("pelotas", "piratini", "mirim"): X[f"solo_{b}"] = m[f"solo_{b}"]
    return X


def futuro_tab(F, h):
    """Resumo das condições previstas até t+h."""
    c = {n: i for i, n in enumerate(FUT)}; o = {}; F = F[:, :h]
    for p in ("patos_sul", "oceano", "pelotas"):
        for v in "uv":
            x = F[:, :, c[f"{v}_{p}"]]; o[f"f_{v}_{p}"] = x.mean(1); o[f"f_{v}_{p}_fim"] = x[:, -min(h, 12):].mean(1)
    for b in ("pelotas", "piratini", "mirim"): o[f"f_ch_{b}"] = F[:, :, c[f"chuva_{b}"]].sum(1)
    o["f_pr"] = F[:, -1, c["pr_oceano"]] - F[:, 0, c["pr_oceano"]]
    return pd.DataFrame(o)
