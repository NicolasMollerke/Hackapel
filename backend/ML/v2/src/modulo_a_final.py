"""Módulo A, fechamento: mistura escolhida nas dobras, intervalos conformais (CQR), teste final único e evento externo de 2024."""
import joblib
from modulo_a_redes import *


def ajusta_tab(X, y, tr):
    c = colunas(X, "tudo"); tr = tr & np.isfinite(y); i = tr & (np.arange(len(tr)) % 2 == 0)
    return dict(c=c, r=ridge().fit(X.loc[i, c], y[i]), m=[hgb(seed=s).fit(X.loc[i, c], y[i]) for s in range(2)], q={q: hgb(q).fit(X.loc[i, c], y[i]) for q in (.05, .95)})


def prev_tab(M, X):
    Z = X[M["c"]]; a = M["r"].predict(Z); g = np.mean([m.predict(Z) for m in M["m"]], 0); lo, hi = M["q"][.05].predict(Z), M["q"][.95].predict(Z); return dict(ridge=a, hgb=g, lo=np.minimum(lo, g), hi=np.maximum(hi, g))


def rede_ens(P, F, E, Y, t, tr, hp, sementes):
    ti, vi = interna(t, tr); return [treinar_rede(P, F, E, Y, ti, vi, hp, s, disp="mps" if hp["tipo"] == "tcn" and torch.backends.mps.is_available() else "cpu") for s in sementes]


def main():
    t00 = time.time(); B, met, prev = montar(); b, po = B["eclusa"], B["porto"]; t = b["t"]; Y = b["Y"]; n0 = b["X"].n0.values; hp = json.loads((EXP / "a_melhor_rede.json").read_text())["hp"]; print("rede", hp, flush=True)
    cE = colunas(b["X"], "tudo_sem_previsao"); P, F = sequencias(b, met); E = b["X"][cE].values.astype("float32"); Yn = Y[HN].values; XH = {h: xh(b, h) for h in H}; oof = []
    for i, (a, f) in enumerate(DOBRAS):
        tr, va = masc_rede(t, Yn, a, f); R = rede_ens(P, F, E, Yn, t, tr, hp, (0, 1)); l = va.any(1); R = np.mean([r[0](P[l], F[l], E[l]) for r in R], 0)
        for h in H:
            t1, v1 = mascaras(t, h, a, f); v1 &= np.isfinite(Y[h].values); M = ajusta_tab(XH[h], Y[h].values, t1); p = prev_tab(M, XH[h][v1]); o = pd.DataFrame(dict(t=t[v1], h=h, dobra=i, n0=n0[v1], y=Y[h].values[v1], **p))
            if h in HN: z = np.full((len(t), 3), np.nan); z[l] = R[:, HN.index(h)]; o[["rede_lo", "rede", "rede_hi"]] = z[v1]
            oof.append(o)
        print("dobra", i, round(time.time() - t00), "s", flush=True)
    O = pd.concat(oof); C = {}; L = []
    for h, g in O.groupby("h"):
        cand = {"hgb": g.hgb, "ridge": g.ridge, "hgb+ridge": (g.hgb + g.ridge) / 2} | ({"rede": g.rede, "hgb+rede": (g.hgb + g.rede) / 2, "hgb+ridge+rede": (g.hgb + g.ridge + g.rede) / 3} if h in HN else {})
        e = {k: np.mean([np.abs(v[g.dobra == i] - g.y[g.dobra == i]).mean() for i in range(3)]) for k, v in cand.items()}; m = min(e, key=e.get); per = np.mean([g.y[g.dobra == i].abs().mean() for i in range(3)])
        for k, v in {**e, "persistencia": per}.items(): L.append(dict(h=h, modelo=k, MAE_cm=100 * v, escolhido=k == m))
        c = cand[m]; s = np.maximum(g.lo - c, 0) * 0 + np.maximum(np.minimum(g.lo, c) - g.y, g.y - np.maximum(g.hi, c)); n = len(s); C[h] = dict(mistura=m, cqr=float(np.quantile(s, .9)), resid=np.quantile(g.y - c, np.linspace(.005, .995, 199)).tolist())
    pd.DataFrame(L).to_csv(COMP / "a_dobras.csv", index=False); print(pd.DataFrame(L).pivot_table(index="modelo", columns="h", values="MAE_cm").round(2).to_string()); print({h: (c["mistura"], round(c["cqr"], 3)) for h, c in C.items()}, flush=True)

    def mistura(h, p, r=None):
        d = dict(hgb=p["hgb"], ridge=p["ridge"]); d |= {"rede": r} if r is not None else {}; return np.mean([d[k] for k in C[h]["mistura"].split("+")], 0)
    res, saida = [], []
    def avaliar(nome, alvo, Fa, corte, filtro, sem_teste_extra=()):
        """Treina na Eclusa até 'corte' e prevê 'alvo' sem tocar nele antes."""
        tr = np.column_stack([t + pd.Timedelta(hours=h) < pd.Timestamp(corte) for h in HN]) & np.isfinite(Yn); R = rede_ens(P, F, E, Yn, t, tr, hp, (0, 1, 2)); fontes = {"previsão arquivada": "F", "tempo observado (teto)": "Fera"}
        for fn, fk in fontes.items():
            al = {**alvo, "F": alvo[fk]}; Pa, Fa = sequencias(al, met); ra = np.stack([r[0](Pa, Fa, alvo["X"][cE].values.astype("float32")) for r in R]); ta = alvo["t"]; k = filtro(ta)
            for h in H:
                M = ajusta_tab(XH[h], Y[h].values, (t + pd.Timedelta(hours=h) < pd.Timestamp(corte))); p = prev_tab(M, xh(al, h)); m = mistura(h, p, ra[:, :, HN.index(h), 1].mean(0) if h in HN else None)
                y = alvo["Y"][h].values; z = alvo["X"].n0.values; lo, hi = np.minimum(p["lo"], m) - C[h]["cqr"], np.maximum(p["hi"], m) + C[h]["cqr"]; c = k & np.isfinite(y); ob = y + z
                for per, q in {"tudo": c, "nível >= 1,8 m": c & (ob >= 1.8)}.items():
                    for mm, v in {"v2": m, "persistencia": 0 * m}.items():
                        r = metricas(ob[q], (v + z)[q], lo=(lo + z)[q] if mm == "v2" else None, hi=(hi + z)[q] if mm == "v2" else None)
                        if r: a, b_ = ob[q], (v + z)[q]; res.append(dict(teste=nome, tempo=fn, periodo=per, h=h, modelo=mm, erro_hora_pico_h=float((ta[q][b_.argmax()] + pd.Timedelta(hours=h) - (ta[q][a.argmax()] + pd.Timedelta(hours=h))) / pd.Timedelta("1h")), **r))
                if fk == "F": saida.append(pd.DataFrame(dict(teste=nome, emissao=ta[c], h=h, obs=ob[c], prev=(m + z)[c], lo=(lo + z)[c], hi=(hi + z)[c], persistencia=z[c])))
        print(nome, round(time.time() - t00), "s", flush=True)
    avaliar("Porto 2024 (treino só até mar/2022)", po, None, "2022-03-20", lambda x: x >= pd.Timestamp("2024-05-10"))
    avaliar("Eclusa jul-dez/2026 (treino até jun/2026)", b, None, TESTE[0], lambda x: (x >= pd.Timestamp(TESTE[0])))
    R = pd.DataFrame(res); R.to_csv(MET / "a_teste_final.csv", index=False); pd.concat(saida).to_parquet(PROC / "a_teste_previsoes.parquet"); print(R[(R.tempo == "previsão arquivada")].pivot_table(index=["teste", "periodo", "modelo"], columns="h", values="MAE_cm").round(1).to_string()); print(R[(R.modelo == "v2") & (R.tempo == "previsão arquivada")].pivot_table(index=["teste", "periodo"], columns="h", values="cobertura90").round(2).to_string())
    O.to_parquet(PROC / "a_oof.parquet"); print("total", round(time.time() - t00), "s")
if __name__ == "__main__": main()
