"""
Leitura e features de chuva, compartilhadas por treinar_modelo.py e prever_futuro.py.

Manter UM único código para treino e previsão evita a inconsistência de antes
(fonte de chuva, fuso horário e janelas acumuladas calculados de formas diferentes).

Formatos aceitos:
  0) "api": baixa do Open-Meteo (histórico ERA5 + previsão), sem chave. Ver carregar_chuva_api().
  1) INMET (CSV oficial, 8 linhas de cabeçalho, horário em UTC)
  2) Meteostat horário (colunas 'time' e 'prcp', em UTC)
  3) Diário simples (colunas 'data' e 'precip_mm', já em horário local)
"""
import json
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

FUSO_LOCAL = "America/Sao_Paulo"
JANELAS = [3, 7, 15, 30, 60]
COLS_METEO = ["precip_1d"] + [f"precip_{j}d" for j in JANELAS]


def _dia_local_a_partir_de_utc(serie_utc):
    """UTC -> dia civil local (sem isso, ~3 h de chuva caem no dia errado)."""
    t = pd.to_datetime(serie_utc, utc=True).dt.tz_convert(FUSO_LOCAL)
    return t.dt.tz_localize(None).dt.floor("D")


def _agregar_horario(instante_utc, prcp):
    df = pd.DataFrame({"t": instante_utc, "prcp": prcp}).dropna(subset=["t"])
    df["data"] = _dia_local_a_partir_de_utc(df["t"])
    g = df.groupby("data")["prcp"]
    return pd.DataFrame({
        "precip_mm": g.sum(min_count=1),
        "horas_validas": g.count(),
    }).reset_index()


def _ler_inmet(caminho):
    df = pd.read_csv(caminho, sep=";", skiprows=8, encoding="latin-1",
                     usecols=[0, 1, 2], dtype=str, header=0)
    df.columns = ["data", "hora", "prcp"]
    hora = df["hora"].str.extract(r"(\d{2})")[0]
    instante = pd.to_datetime(df["data"].str.replace("/", "-") + " " + hora + ":00",
                              errors="coerce")
    prcp = pd.to_numeric(df["prcp"].str.replace(",", ".", regex=False), errors="coerce")
    prcp = prcp.where(prcp > -999)          # INMET usa -9999 para dado ausente
    return _agregar_horario(instante, prcp)


def _ler_meteostat(df):
    instante = pd.to_datetime(df["time"])
    prcp = pd.to_numeric(df["prcp"], errors="coerce")
    return _agregar_horario(instante, prcp)


def _ler_diario(df):
    out = pd.DataFrame({
        "data": pd.to_datetime(df["data"]).dt.floor("D"),
        "precip_mm": pd.to_numeric(df["precip_mm"], errors="coerce"),
    })
    out = out.groupby("data", as_index=False)["precip_mm"].sum(min_count=1)
    out["horas_validas"] = 24
    return out


def _eh_inmet(caminho):
    with open(caminho, "r", encoding="latin-1") as f:
        return f.readline().upper().startswith("REGIAO")


def carregar_chuva_diaria(caminho):
    """Devolve um DataFrame diário contínuo com precip_mm, horas_validas e janelas acumuladas.

    As janelas exigem a janela completa (min_periods = tamanho): o acumulado de 30 dias
    de uma data só existe se houver 30 dias de histórico. Antes, min_periods=1 subestimava
    o acumulado do começo da série.
    """
    if _eh_inmet(caminho):
        diario = _ler_inmet(caminho)
    else:
        df = pd.read_csv(caminho)
        if {"time", "prcp"} <= set(df.columns):
            diario = _ler_meteostat(df)
        elif {"data", "precip_mm"} <= set(df.columns):
            diario = _ler_diario(df)
        else:
            raise ValueError(f"Formato de chuva não reconhecido. Colunas: {list(df.columns)}")

    return _janelas(diario)


def _janelas(diario):
    grade = pd.DataFrame({"data": pd.date_range(diario["data"].min(), diario["data"].max(), freq="D")})
    diario = grade.merge(diario, on="data", how="left").sort_values("data").reset_index(drop=True)
    diario["horas_validas"] = diario["horas_validas"].fillna(0).astype(int)
    diario["precip_mm"] = diario["precip_mm"].fillna(0.0)   # dia sem nenhuma leitura conta 0 (veja horas_validas)

    diario["precip_1d"] = diario["precip_mm"]
    for j in JANELAS:
        diario[f"precip_{j}d"] = diario["precip_mm"].rolling(j, min_periods=j).sum()
    return diario

# ---------------------------------------------------------------------------- API
# Mesmo ponto no treino e na previsão (estação INMET A887, Capão do Leão).
LAT, LON = -31.8025, -52.4072
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
FORECAST = "https://api.open-meteo.com/v1/forecast"


def _get(url, params, tentativas=4):
    import requests
    for i in range(tentativas):
        r = requests.get(url, params=params, timeout=120)
        if r.status_code == 429:                      # limite da API gratuita: espera e tenta de novo
            time.sleep(65 * (i + 1))
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError("Open-Meteo limitou as requisições; tente de novo em alguns minutos.")


def _horario_para_diario(j):
    h = pd.DataFrame(j["hourly"])
    df = pd.DataFrame({"data": pd.to_datetime(h["time"]).dt.floor("D"),
                       "prcp": pd.to_numeric(h["precipitation"], errors="coerce")})
    g = df.groupby("data")["prcp"]
    return pd.DataFrame({"precip_mm": g.sum(min_count=1), "horas_validas": g.count()}).reset_index()


def carregar_chuva_api(inicio, fim=None, dias_previsao=3, cache=None):
    """Chuva diária do Open-Meteo, já no horário local, no mesmo formato de carregar_chuva_diaria().

    - inicio..(hoje-6 dias): histórico (ERA5/ERA5-Land)
    - últimos dias + `dias_previsao` à frente: API de previsão (past_days + forecast_days)
    `cache`: pasta onde salvar as respostas (evita baixar de novo e permite rodar sem internet).
    """
    hoje = date.today()
    fim = pd.Timestamp(fim or hoje + timedelta(days=dias_previsao)).date()
    corte = hoje - timedelta(days=6)
    base = dict(latitude=LAT, longitude=LON, hourly="precipitation", timezone="America/Sao_Paulo")
    partes = []
    ini = pd.Timestamp(inicio).date()
    if ini < corte:
        a = _baixar(ARCHIVE, dict(base, start_date=str(ini), end_date=str(min(fim, corte - timedelta(days=1)))), cache)
        partes.append(_horario_para_diario(a))
    if fim >= corte:
        p = _baixar(FORECAST, dict(base, past_days=7, forecast_days=min(max((fim - hoje).days + 1, 1), 16)), cache)
        partes.append(_horario_para_diario(p))
    diario = pd.concat(partes).drop_duplicates("data", keep="last")
    diario = diario[(diario.data >= pd.Timestamp(ini)) & (diario.data <= pd.Timestamp(fim))]
    return _janelas(diario)


def _baixar(url, params, cache):
    if cache:
        Path(cache).mkdir(parents=True, exist_ok=True)
        nome = Path(cache) / (("arquivo" if "archive" in url else "previsao") + f"_{params.get('start_date', date.today())}_{params.get('end_date', '')}.json")
        if nome.exists() and ("archive" in url or time.time() - nome.stat().st_mtime < 3 * 3600):
            return json.loads(nome.read_text())
        j = _get(url, params)
        nome.write_text(json.dumps(j))
        return j
    return _get(url, params)
