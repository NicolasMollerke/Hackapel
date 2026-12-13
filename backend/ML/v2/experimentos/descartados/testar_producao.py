"""Mesmo teste final, agora com a receita que vai para a operação (ridge + árvores). Nada é escolhido aqui."""
from treinar_producao import *
B, met, _ = montar(); b, po = B["eclusa"], B["porto"]; t = b["t"]; L = []; PV = []
for nome, al, corte, ini in (("Porto 2024", po, "2022-03-20", "2024-05-10"), ("Eclusa jul-dez/2026", b, TESTE[0], TESTE[0])):
    for h in H:
        X = xh(b, h); y = b["Y"][h].values; cq = []
        for a, f in [d for d in DOBRAS if d[1] <= corte]: tr, va = mascaras(t, h, a, f); va &= np.isfinite(y); c, lo, hi = prev(ajusta(X, y, tr), X[va]); cq.append(np.quantile(np.maximum(lo - y[va], y[va] - hi), .9))
        q = float(np.mean(cq)); c, lo, hi = prev(ajusta(X, y, t + pd.Timedelta(hours=h) < pd.Timestamp(corte)), xh(al, h)); z = al["X"].n0.values; ob = al["Y"][h].values + z; k = (al["t"] >= pd.Timestamp(ini)) & np.isfinite(ob)
        PV.append(pd.DataFrame(dict(teste=nome, h=h, obs=ob[k], prev=(c + z)[k], hi=(hi + q + z)[k], persistencia=z[k])))
        for per, m in (("tudo", k), ("nível >= 1,8 m", k & (ob >= 1.8))): L.append(dict(teste=nome, periodo=per, h=h, MAE_persistencia_cm=100 * np.abs(ob - z)[m].mean(), **metricas(ob[m], (c + z)[m], lo=(lo - q + z)[m], hi=(hi + q + z)[m])))
d = pd.DataFrame(L); d.to_csv(MET / "a_teste_producao.csv", index=False); print(d[["teste", "periodo", "h", "n", "MAE_persistencia_cm", "MAE_cm", "vies_cm", "cobertura90"]].round(2).to_string())
p = pd.concat(PV); r = []
for (a, h), g in p[p.persistencia < 2.10].groupby(["teste", "h"]):
    o = g.obs >= 2.10
    if o.sum() >= 5: r.append(dict(teste=a, h=h, reais=int(o.sum()), central=((g.prev >= 2.10) & o).sum() / o.sum(), limite_alto=((g.hi >= 2.10) & o).sum() / o.sum(), falsos_alto=int(((g.hi >= 2.10) & ~o).sum())))
r = pd.DataFrame(r); r.to_csv(MET / "a_cruzamento_210_producao.csv", index=False); print(r.round(2).to_string())
for a, g in p[(p.h == 24) & (p.obs - p.persistencia >= .2)].groupby("teste"): print(a, "subidas 24 h: viés cm", round(100 * (g.prev - g.obs).mean(), 1), "acima do intervalo", round((g.obs > g.hi).mean(), 2))
