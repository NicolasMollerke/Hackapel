"""Cenários no pico de 2024 contra cadastro e mapas, convergência do Monte Carlo, sensibilidade e tabela final da ablação (1 a 6)."""
from modulo_b import *
from nucleo import *
from pacote import Pacote


def main():
    P = Pacote(); ca = P.casas(); w = P.casa_n; cad = P.g["casa_cad"].astype(float); rng = np.random.default_rng(0); c = dados(); y = c.cadastro.values; pkc = P.em(c.pix.values); z, tr, _ = grade(); mp = P.mapa(); m = np.load(PROC / "mapas2024.npz"); obs = {"UFPel": m["ufpel"], "Prefeitura": m["prefeitura"], "Satélite 26/05": np.load(BRUTO / "satelite/s2/2024-05-26.npz")["agua"]}; L, A = [], []
    # E (bombas paradas) precisa de chuva: a do ERA5 nas 24 h até o pico do Porto (27/05/2024, 18h)
    ch = round(float(pd.read_parquet(PROC / "era5.parquet").chuva_pelotas["2024-05-26 19:00":"2024-05-27 18:00"].sum()))
    for k in "ABCDE":
        mm = ch if k == "E" else 0
        for nome, t in (("Porto 3,12 - 0,17", 2.95), ("Laranjal 2,88 - 0,016", 2.86)):
            p = prob(pkc, P.cal, t, k, mm); L.append(dict(cenario=k, agua=nome, **avaliar(y, p, p >= .5), chuva_mm=mm)); q = prob(mp, P.cal, t, k, mm) >= .5
            for o, M in obs.items(): v = M.ravel()[P.pix].astype(bool); A.append(dict(cenario=k, agua=nome, mapa=o, previsto_km2=q.sum() / 1e4, observado_km2=v.sum() / 1e4, precisao=(q & v).sum() / q.sum(), recall=(q & v).sum() / v.sum(), IoU=(q & v).sum() / (q | v).sum()))
    import json
    enc = json.loads((COMP / "enchimento_passagem.json").read_text()); T = []      # D com tempo de enchimento, em arquivo próprio: não mexe em A a E
    for hr in (6, 12, 24, 48, 72, 168, 395):                                          # 395 h = tempo em que o canal ficou acima da passagem em 2024
        p = prob_enchimento(pkc, P.cal, 2.95, hr, enc); q = prob_enchimento(mp, P.cal, 2.95, hr, enc) >= .5; v = m["ufpel"].ravel()[P.pix]; pol = mp["comp"] == enc["compartimento"]
        T.append(dict(horas=hr, agua_interna_m=agua_enchimento(mp, 2.95, hr, enc), polder_alagado_pct=100 * q[pol].mean(), area_km2=q.sum() / 1e4, IoU_area_ufpel=(q & v).sum() / (q | v).sum(), **avaliar(y, p, p >= .5)))
    T = pd.DataFrame(T); T.to_csv(COMP / "enchimento_2024.csv", index=False); print(T.round(3).to_string())
    s = np.load(PROC / "mapas2024.npz")
    sim = pm.mancha(z, 2.95, pm.sementes_agua(z)).ravel()[P.pix]
    for o, M in obs.items(): v = M.ravel()[P.pix].astype(bool); A.append(dict(cenario="simulador v1 sem dique", agua="Porto 3,12 - 0,17", mapa=o, previsto_km2=sim.sum() / 1e4, observado_km2=v.sum() / 1e4, precisao=(sim & v).sum() / sim.sum(), recall=(sim & v).sum() / v.sum(), IoU=(sim & v).sum() / (sim | v).sum()))
    L, A = pd.DataFrame(L), pd.DataFrame(A); L.to_csv(COMP / "cenarios_2024_domicilios.csv", index=False); A.to_csv(COMP / "cenarios_2024_area.csv", index=False); print(L[["cenario", "agua", "previstos", "corretos", "falsos_alarmes", "nao_identificados", "precisao", "recall", "F1", "IoU", "Brier"]].round(3).to_string()); print(A.round(3).to_string())
    r = np.linspace(-.17, .17, 199); R = []
    for n in (100, 250, 500, 1000, 2000, 4000, 8000):
        for k in "AD":
            v = np.array([np.quantile(monte_carlo(ca, w, P.cal, amostras_nivel(3.12, r, 0, n, np.random.default_rng(s_)), k, np.random.default_rng(100 + s_), grade=np.arange(2.5, 3.4, .02))[0], [.05, .5, .95]) for s_ in range(12)]); R.append(dict(n=n, cenario=k, **{f"dp_{a}_pct": 100 * v[:, i].std() / v[:, i].mean() for i, a in enumerate(("p05", "p50", "p95"))}))
    R = pd.DataFrame(R); R.to_csv(MET / "mc_convergencia.csv", index=False); print(R.round(2).to_string())
    S, b0 = [], {k: (w * prob(ca, P.cal, 2.95, k)).sum() for k in "AD"}
    def dif(f, nome, lo, hi): S.append(dict(fator=nome, **{f"{k}_{a}": round(f(k, v) - b0[k]) for k in "AD" for a, v in (("min", lo), ("max", hi))}))
    dif(lambda k, v: (w * prob(ca, P.cal, 2.95 + v, k)).sum(), "nível do canal ±15 cm", -.15, .15); dif(lambda k, v: (w * prob(ca, P.cal, 2.95 + v, k)).sum(), "referência vertical da régua ±9 cm", -.09, .09)
    dif(lambda k, v: (w * prob(ca, {**P.cal, "desvio": P.cal["desvio"] + v}, 2.95, k)).sum(), "deslocamento da calibração ±10 cm", .1, -.1)
    dif(lambda k, v: (w * prob(ca, {**P.cal, "tau": P.cal["tau"] * v}, 2.95, k)).sum(), "dispersão da curva x0,5 e x2", .5, 2); dif(lambda k, v: (w * prob(ca, P.cal, 2.95, k, 150., v)).sum(), "150 mm em 24 h: bombas 100% e 0%", 1., 1e-9)
    S.append(dict(fator="estado do dique: de A para B, C e D", A_min=0, A_max=round(b0["D"] - b0["A"]), D_min=round(b0["A"] - b0["D"]), D_max=0)); S = pd.DataFrame(S); S.to_csv(MET / "sensibilidade.csv", index=False); print({k: round(v) for k, v in b0.items()}); print(S.to_string())
    t = pd.read_csv(COMP / "ablacao_domicilios.csv"); u = pd.read_csv(COMP / "ablacao_redes.csv"); x = P.cal["cidade_inteira_cenario_A"]
    f = pd.concat([t, pd.DataFrame([dict(modelo="4 + meteorologia", tipo="não avaliável com um único evento rotulado por domicílio")]), u, pd.DataFrame([dict(modelo="6 probabilístico, cenário A (fora da dobra)", tipo="física calibrada", **x)])], ignore_index=True); f.to_csv(COMP / "ablacao_completa.csv", index=False)
if __name__ == "__main__": main()
