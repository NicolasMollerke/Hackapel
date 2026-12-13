"""Leitura das séries de nível com controle de qualidade. Nada é inventado: suspeito vira ausente e fica registrado."""
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np, pandas as pd
V2 = Path(__file__).resolve().parents[1]
ANA = V2 / "dados_brutos/ana"
LAGOA = {"laranjal": "87955000", "sao_lourenco": "87921000", "arambare": "87540000", "rio_grande": "87980000",
         "ipanema": "87460120", "ilha_pintada": "87450005", "coatis": "87500020"}
RIOS = {"camaqua": "87905000", "arroio_pelotas": "88850000", "jaguarao": "88300000", "pedro_osorio": "88641000", "fragata": "88750000"}


def convencional(cod, pasta="cotas", campo="Cota"):
    """Leituras às 7h e 17h (m). Dado consistido tem prioridade sobre o bruto."""
    f = ANA / pasta / f"{cod}.xml"
    linhas = []
    for s in ET.parse(f).getroot().findall(".//SerieHistorica"):
        ini = pd.Timestamp(s.findtext("DataHora").strip()); cons = int(s.findtext("NivelConsistencia") or 1)
        media = s.findtext("MediaDiaria") == "1"
        for dia in range(1, ini.days_in_month + 1):
            v = s.findtext(f"{campo}{dia:02d}")
            if v not in (None, ""): linhas.append((ini.normalize().replace(day=dia), ini.hour, media, cons, float(v)))
    d = pd.DataFrame(linhas, columns=["dia", "hora", "media", "cons", "v"])
    d["v"] /= 100 if pasta == "cotas" else 1
    return d


def limpar(s, limiar=0.6, jan=5):
    """Remove erro de digitação: salto isolado em relação à mediana móvel dos vizinhos. Devolve série e nº removido."""
    med = s.rolling(jan, center=True, min_periods=3).median()
    ruim = (s - med).abs() > limiar
    return s.mask(ruim), int(ruim.sum())


def diaria(cod, limiar=0.6):
    """Média diária: consistida > média bruta > média das leituras 7h/17h."""
    d = convencional(cod)
    a = d[d.media & (d.cons == 2)].groupby("dia").v.mean(); b = d[d.media & (d.cons == 1)].groupby("dia").v.mean()
    c = d[~d.media].groupby("dia").v.mean()
    s = a.combine_first(b).combine_first(c); s.index = pd.DatetimeIndex(s.index)
    return limpar(s.sort_index().asfreq("D"), limiar)


def leituras(cod, limiar=0.6):
    """Série instantânea 7h/17h (hora local)."""
    d = convencional(cod); d = d[~d.media].sort_values("cons").drop_duplicates(["dia", "hora"], keep="last")
    s = pd.Series(d.v.values, index=pd.DatetimeIndex(d.dia) + pd.to_timedelta(d.hora, "h")).sort_index()
    return limpar(s, limiar)


def telemetria(cod, limiar=0.25, freq="h"):
    """Horária: mediana das leituras de 15 min já disponíveis no fechamento da hora. Lacunas continuam lacunas."""
    r = []
    for f in sorted((ANA / "telemetria").glob(f"{cod}_*.xml")):
        for x in ET.parse(f).getroot().iter("DadosHidrometereologicos"):
            v = x.findtext("Nivel")
            if v: r.append((x.findtext("DataHora").strip(), float(v) / 100))
    if not r: return pd.Series(dtype=float), 0
    s = pd.DataFrame(r, columns=["t", "v"]); s["t"] = pd.to_datetime(s.t)
    s = s.groupby("t").v.median().sort_index()
    h = s.resample(freq, label="right", closed="right").median()
    return limpar(h, limiar, 7)
