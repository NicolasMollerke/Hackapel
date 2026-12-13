"""Baixa séries diárias convencionais (HidroSerieHistorica) e telemetria da ANA. Guarda o XML original."""
import sys, time, json, calendar
from pathlib import Path
from datetime import date, datetime
import xml.etree.ElementTree as ET
import requests
V2 = Path(__file__).resolve().parents[1]
OUT = V2 / "dados_brutos/ana"
URL = "https://telemetriaws1.ana.gov.br/ServiceANA.asmx/"
COTAS = {  # código: descrição
    "88800000": "Pelotas (Canal) 1964-71", "88810000": "Porto de Pelotas 1935-76", "88811000": "São Gonçalo - Barra 1966-83",
    "88900000": "Santa Izabel (São Gonçalo/Mirim)", "87955000": "Laranjal (Patos)", "87921000": "São Lourenço (Patos)",
    "87540000": "Arambaré (Patos)", "87980000": "Rio Grande / Regatas", "87990000": "Barra do Rio Grande 1942-48",
    "87450005": "Ilha da Pintada (Guaíba)", "87460120": "Ipanema (Guaíba)", "87500020": "Ponta dos Coatis (Guaíba)",
    "87450003": "Praça da Harmonia (Guaíba) 1941-2008", "87450000": "Porto Alegre 1929-52", "87510000": "Itapoã 1940-80",
    "87905000": "Passo do Mendonça (Camaquã)", "88850000": "Ponte Cordeiro de Farias (Arroio Pelotas)", "87915000": "Pacheca (Camaquã)",
    "88790000": "Pelotas - Porto 1941-65", "88700000": "São Gonçalo - Foz Piratini 1964-77", "88790400": "Barra do São Gonçalo 1966-75",
    "88050000": "Santa Vitória - Porto (Mirim) 1943-90", "88300000": "Ponte Jaguarão", "88641000": "Pedro Osório (Piratini)",
    "88750000": "Passo dos Carros (Arroio Fragata)", "88575000": "Cerro Chato", "88260000": "Passo das Pedras (Jaguarão)"}
VAZAO = ["87905000", "88850000", "88641000", "88750000", "88260000", "88300000"]
TELE = ["88810100", "88690050", "88690051", "88700010", "88406000", "88365010", "88640950", "88640951", "88060210", "87955001", "87953000", "87920990", "87539990", "87979800", "87991100", "87450004", "87242000", "87905000", "87450020", "87444000", "88851000", "87980000"]


def pega(rota, params, tent=4):
    for i in range(tent):
        try:
            r = requests.get(URL + rota, params=params, timeout=90)
            r.raise_for_status()
            return r.content
        except Exception as e:
            if i == tent - 1:
                print("FALHA", params, str(e)[:120], flush=True); return None
            time.sleep(3 * (i + 1))


def series():
    for tipo, pasta, cods in [(1, "cotas", COTAS), (3, "vazao", VAZAO)]:
        for c in cods:
            f = OUT / pasta / f"{c}.xml"
            if f.exists(): continue
            b = pega("HidroSerieHistorica", dict(codEstacao=c, dataInicio="01/01/1900", dataFim="", tipoDados=tipo, nivelConsistencia=""))
            if b is None: continue
            n = len(ET.fromstring(b).findall(".//SerieHistorica"))
            print(pasta, c, COTAS.get(c, ""), "meses:", n, flush=True)
            if n: f.write_bytes(b)
            time.sleep(.5)


def telemetria(ini=2012):
    hoje = date.today()
    for c in TELE:
        tot = 0
        for y in range(ini, hoje.year + 1):
            for m in (1, 4, 7, 10):
                a = date(y, m, 1)
                if a > hoje: break
                b = date(y, m + 2, calendar.monthrange(y, m + 2)[1])
                f = OUT / "telemetria" / f"{c}_{y}-{m:02d}.xml"
                vazio = f.with_suffix(".vazio")
                if b < hoje and (f.exists() or vazio.exists()): continue
                x = pega("DadosHidrometeorologicos", dict(codEstacao=c, dataInicio=a.strftime("%d/%m/%Y"), dataFim=min(b, hoje).strftime("%d/%m/%Y")))
                if x is None: continue
                n = x.count(b"<Nivel>")
                tot += n
                if n: f.write_bytes(x)
                elif b < hoje: vazio.touch()
                time.sleep(.2)
        print("telemetria", c, "leituras novas:", tot, flush=True)


if __name__ == "__main__":
    series()
    telemetria(int(sys.argv[1]) if len(sys.argv) > 1 else 2012)
