"""Grava resultados/app/ no formato que backend/scripts/importar_motor.py já lê. NÃO grava no banco.
Tempo severo e suscetibilidade por bloco continuam vindo do modelo v1; nível, manchas e domicílios vêm do v2.
'dique funcionando' = cenário A; 'sem dique' = cenário D (simulação condicional). Uso: depois de prever.py."""
import sys
from prever import *
from prever import RES
ML = V2.parent; sys.path.insert(0, str(ML)); sys.path.insert(0, str(ML.parent)); APP = RES / "app"


def main():
    import geopandas as gpd, modelo as v1
    doc = json.loads((RES / "previsao_enchentes.json").read_text()); n0 = doc["leitura"]["nivel_m"]; reg = doc["leitura"]["regua"]; v1.SAIDA = APP
    for p in (ML / "dados/real", ML / "ml_chuva/cache_chuva"): p.mkdir(parents=True, exist_ok=True)      # caches do v1, fora do git (o rodar_mare faz igual)
    v1.prever(regua_atual=max(n0, v1.K0), fonte_regua=doc["leitura"]["fonte"], log=lambda *_: None); pn = json.loads((APP / "painel.json").read_text()); P = Pacote(); ca, pk = P.casas(), P.mapa(); bl = json.loads((v1.ART / "bairros.json").read_text()); dom = np.load(v1.ART / "domicilios.npz"); bx = np.full(P.valido.size, -1, "int16")
    # bairro de cada pixel com casa: a grade de 10 m é a mesma do v1
    if np.load(v1.ART / "limiares.npz")["z"].shape == P.shape: bx[dom["pix"]] = dom["bairro"]
    else: raise SystemExit("A grade do v1 mudou; refaça o pacote.")
    dm = np.mean(DESLOC[reg]); hz, pol, bai = [], [], []; feitos = set()
    for d in doc["horizontes"]:
        if d["h"] not in (0, 24, 48, 72): continue
        nv = round(d["nivel"]["p50"], 2); cen = d["cenarios"]; hz.append(dict(horizonte_dias=d["h"] // 24, nivel_central_m=nv, nivel_min_m=round(d["nivel"]["p05"], 2), nivel_max_m=round(d["nivel"]["p95"], 2), domicilios={f"{a}_{b}": cen[c]["domicilios"][q] for a, q in (("min", "p05"), ("central", "p50"), ("max", "p95")) for b, c in (("resiste", "A"), ("falha", "D"))}))
        if nv in feitos: continue
        feitos.add(nv)
        for nome, c in (("dique funcionando", "A"), ("sem dique", "D")):
            for g in poligonos(P, pk, nv + dm, c, {}): pol.append(dict(dique=nome, nivel_regua_m=nv, profundidade=g["profundidade"], geometry=g["geometry"]))
            p = P.casa_n * prob(ca, P.cal, nv + dm, c); t = pd.DataFrame(dict(b=bx[P.casa_pix], p=p, z=p * np.maximum(nv + dm - ca["cota"], 0))).query("b>=0").groupby("b").sum(); t = t[t.p >= .5]
            bai += [dict(bairro=bl[i], domicilios=int(round(r.p)), prof_media_m=round(r.z / r.p, 2), dique=nome, nivel_regua_m=nv) for i, r in t.iterrows()]
    pn |= dict(modelo=f"{VERSAO} · régua {reg}",   # o importador reaproveita manchas por versão e nível: cada régua tem sua referência vertical
         horizontes=hz, regua_atual=dict(valor_m=round(n0, 2), fonte=doc["leitura"]["fonte"]), enchente=dict(rotulo=doc["rotulo"], avisos=doc["avisos"], limites=doc["limites"], calibracao_2024=P.cal["cidade_inteira_cenario_A"])); (APP / "painel.json").write_text(json.dumps(pn, ensure_ascii=False, indent=1, default=str))
    g = gpd.GeoDataFrame(pol, geometry="geometry", crs=P.crs) if pol else gpd.GeoDataFrame(dict(dique=[], nivel_regua_m=[], profundidade=[], geometry=[]), crs=P.crs); g.to_crs(4326).to_file(APP / "cenarios_mancha.geojson", driver="GeoJSON"); pd.DataFrame(bai, columns=["bairro", "domicilios", "prof_media_m", "dique", "nivel_regua_m"]).to_csv(APP / "cenarios_por_bairro.csv", index=False); (APP / "cenarios_resumo.csv").unlink(missing_ok=True)
if __name__ == "__main__": main()
