"""Meteorologia por bacia: ERA5 horário (Open-Meteo), NASA POWER diário desde 1981 e PREVISÕES ARQUIVADAS (previous runs)."""
import json, sys, time
from pathlib import Path
from datetime import date, timedelta
import requests, pandas as pd
V2 = Path(__file__).resolve().parents[1]
M, G = V2 / "dados_brutos/meteo", V2 / "dados_brutos/gfs"
PONTOS = {  # ponto: (lat, lon, papel)
    "pelotas": (-31.77, -52.34, "chuva local e vento no canal"),
    "patos_sul": (-31.40, -51.60, "vento sobre a Lagoa dos Patos (sul)"),
    "patos_norte": (-30.70, -51.20, "vento sobre a Lagoa dos Patos (norte)"),
    "oceano": (-32.30, -52.00, "vento e pressão na barra do Rio Grande"),
    "mirim": (-32.70, -53.10, "Lagoa Mirim"),
    "piratini": (-31.70, -53.10, "bacia do Piratini"),
    "camaqua": (-30.95, -53.00, "bacia do Camaquã"),
    "jacui": (-29.60, -53.00, "bacia do Jacuí"),
    "taquari": (-28.90, -51.90, "bacia do Taquari-Antas"),
}
HORA = ["precipitation", "temperature_2m", "relative_humidity_2m", "pressure_msl", "wind_speed_10m", "wind_direction_10m",
        "wind_gusts_10m", "et0_fao_evapotranspiration", "soil_moisture_0_to_7cm", "soil_moisture_28_to_100cm"]
PREV = ["precipitation", "wind_speed_10m", "wind_direction_10m", "pressure_msl"]


def pega(url, params, tent=8):
    for i in range(tent):
        try:
            r = requests.get(url, params=params, timeout=180)
        except Exception as e:
            print("rede:", str(e)[:100], flush=True); time.sleep(10); continue
        if r.status_code == 429:
            print("limite:", r.text[:120], flush=True); time.sleep(65 if "inute" in r.text else 900); continue
        if r.status_code == 400: raise ValueError(r.text[:300])
        if r.ok: return r.json()
        time.sleep(8)
    raise RuntimeError("sem resposta")


def power():
    for p, (la, lo, _) in PONTOS.items():
        f = M / f"power_{p}.csv"
        if f.exists(): continue
        j = pega("https://power.larc.nasa.gov/api/temporal/daily/point", dict(parameters="PRECTOTCORR,WS10M,WD10M,WS10M_MAX,PS,T2M,RH2M,GWETROOT",
                 community="RE", latitude=la, longitude=lo, start="19810101", end=(date.today() - timedelta(days=4)).strftime("%Y%m%d"), format="JSON"))
        d = pd.DataFrame(j["properties"]["parameter"]); d.index = pd.to_datetime(d.index)
        d.replace(-999, float("nan")).rename_axis("data").to_csv(f); print("POWER", p, len(d), flush=True)


def era5(ini=2019):
    fim = date.today() - timedelta(days=6)
    for p, (la, lo, _) in PONTOS.items():
        for a in range(ini, fim.year + 1):
            f = M / f"era5_{p}_{a}.csv.gz"
            if f.exists(): continue
            j = pega("https://archive-api.open-meteo.com/v1/archive", dict(latitude=la, longitude=lo, start_date=f"{a}-01-01",
                     end_date=min(date(a, 12, 31), fim).isoformat(), hourly=",".join(HORA), timezone="GMT", wind_speed_unit="ms", models="era5"))
            pd.DataFrame(j["hourly"]).to_csv(f, index=False); time.sleep(1.5)
        print("ERA5", p, flush=True)


def previstas(dias=(1, 2, 3, 5, 7)):
    """Valor que a rodada de N dias antes previa para cada hora. É o que um sistema real teria em mãos."""
    fim = date.today() - timedelta(days=2)
    vs = [f"{v}_previous_day{d}" for d in dias for v in PREV]
    for p, (la, lo, _) in PONTOS.items():
        for a in (2024, 2025, 2026):
            f = G / f"prev_{p}_{a}.csv.gz"
            if f.exists(): continue
            j = pega("https://previous-runs-api.open-meteo.com/v1/forecast", dict(latitude=la, longitude=lo, start_date=f"{a}-01-01",
                     end_date=min(date(a, 12, 31), fim).isoformat(), hourly=",".join(vs), timezone="GMT", wind_speed_unit="ms", models="gfs_seamless"))
            d = pd.DataFrame(j["hourly"]); d.to_csv(f, index=False)
            print("previsões", p, a, "não nulos dia1/dia7:", d.filter(like="day1").notna().all(axis=1).sum(), d.filter(like="day7").notna().all(axis=1).sum(), flush=True)
            time.sleep(1.5)


if __name__ == "__main__":
    for f in (power, previstas, era5):
        try: f()
        except Exception as e: print("!!", f.__name__, e, flush=True)
    (M / "pontos.json").write_text(json.dumps(PONTOS, ensure_ascii=False, indent=1))
    print("FIM", flush=True)
