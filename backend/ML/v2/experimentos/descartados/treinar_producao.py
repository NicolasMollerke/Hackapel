"""Treina a versão de produção do nível (só scikit-learn) com tudo o que existe. Resíduos e CQR vêm de dobras progressivas."""
import sys, joblib
from modulo_a import *


def ajusta(X, y, tr):
    c = colunas(X, "tudo"); i = tr & np.isfinite(y) & (np.arange(len(tr)) % 2 == 0)
    return dict(c=c, r=ridge().fit(X.loc[i, c], y[i]), m=[hgb(seed=s).fit(X.loc[i, c], y[i]) for s in range(2)], q={q: hgb(q).fit(X.loc[i, c], y[i]) for q in (.05, .95)})


def prev(M, X):
    Z = X[M["c"]]; c = (M["r"].predict(Z) + np.mean([m.predict(Z) for m in M["m"]], 0)) / 2; return c, np.minimum(M["q"][.05].predict(Z), c), np.maximum(M["q"][.95].predict(Z), c)


def treinar(arq, dobras=None, log=print):
    B, met, _ = montar(); b, po = B["eclusa"], B["porto"]; t = b["t"]; out = {}; cq, rs, erro = {}, {}, {}
    if dobras is None: dobras = DOBRAS + [("2026-07-01", str(t.max().date()))]
    for h in H:
        X = xh(b, h); y = b["Y"][h].values; s, r, e = [], [], []
        for a, f in dobras:
            tr, va = mascaras(t, h, a, f); va &= np.isfinite(y); c, lo, hi = prev(ajusta(X, y, tr), X[va]); s.append(np.maximum(lo - y[va], y[va] - hi)); r.append(y[va] - c); e.append(np.abs(r[-1]).mean())
        cq[h] = float(np.mean([np.quantile(x, .9) for x in s])); rs[h] = np.quantile(np.concatenate(r), np.linspace(.005, .995, 199)); erro[h] = float(100 * np.mean(e))
        out[h] = ajusta(pd.concat([X, xh(po, h)], ignore_index=True), np.r_[y, po["Y"][h].values], np.ones(len(y) + len(po["t"]), bool)); log("h", h, "MAE dobras", round(erro[h], 2), "cqr", round(cq[h], 3), flush=True)
    q = b["X"].quantile([.001, .999]); joblib.dump(dict(modelos=out, cqr=cq, resid=rs, horizontes=H, mistura="hgb+ridge", mae_cm=erro, faixas=pd.DataFrame(dict(lo=q.iloc[0], hi=q.iloc[1])), treinado_ate=str(t.max())), arq, compress=3); return erro


if __name__ == "__main__": t0 = time.time(); treinar(MODELOS / "nivel_canal_v2.joblib"); print("tempo", round(time.time() - t0), "s")
