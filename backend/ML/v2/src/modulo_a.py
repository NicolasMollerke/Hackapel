"""Módulo A: previsão do nível do canal (1 h a 7 dias) com incerteza.
Escolha de modelo/hiperparâmetro: só dobras progressivas até 30/06/2026. Teste final: jul-dez/2026 (cheia nunca vista) e, à parte, 2024 no Porto."""
import json, sys, time, warnings
from nivel_dados import *
from sklearn.ensemble import HistGradientBoostingRegressor as HGB
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
warnings.filterwarnings("ignore")
Q = [.05, .5, .95]
DOBRAS = [("2021-07-01", "2022-03-15"), ("2025-04-01", "2025-10-01"), ("2025-10-01", "2026-07-01")]
TESTE = ("2026-07-01", "2026-12-13")


def montar():
    met, prev, niv = era5(), previsto(), niveis(); B = {}
    # ERA5 sai com ~5 dias de atraso: no fim da série, o passado recente vem da previsão de 1 dia (o que se teria na prática)
    met = met.reindex(pd.date_range(met.index[0], prev[1].index[-1], freq="h")); met = met.fillna(prev[1].reindex(met.index)[[c for c in prev[1]]].reindex(columns=met.columns))
    for nome, s in niv.items():
        X = tabela(s, met); t = X.index[X.n0.notna()]; X = X.loc[t]
        Y = pd.DataFrame({h: s.reindex(t + pd.Timedelta(hours=h)).values - X.n0.values for h in H}, index=t)
        gfs = futuro_seq(t, "gfs", met, prev); era = futuro_seq(t, "era5", met, prev)
        antigo = t < "2024-01-10"; mistura = np.where(antigo[:, None, None], era, gfs)
        B[nome] = dict(X=X, Y=Y, F=mistura, Fera=era, t=t, s=s)
    return B, met, prev


def metricas(y, p, s0=None, lo=None, hi=None):
    k = np.isfinite(y) & np.isfinite(p); y, p = y[k], p[k]
    if len(y) < 30: return {}
    e = p - y; r = np.corrcoef(y, p)[0, 1]
    o = dict(n=len(y), MAE_cm=100 * np.abs(e).mean(), RMSE_cm=100 * np.sqrt((e**2).mean()), NSE=1 - (e**2).sum() / ((y - y.mean())**2).sum(),
             KGE=1 - np.sqrt((r - 1)**2 + (p.std() / y.std() - 1)**2 + (p.mean() / y.mean() - 1)**2), vies_cm=100 * e.mean(), erro_pico_cm=100 * (p.max() - y.max()))
    if lo is not None:
        a, b = lo[k], hi[k]; o |= dict(cobertura90=((y >= a) & (y <= b)).mean(), largura_cm=100 * (b - a).mean())
    return o


GRUPOS = {"nivel": lambda c: c[0] in "ndm" and not c.startswith("dpr"), "vento": lambda c: c[:2] in ("u_", "v_") or c in ("pr", "dpr24", "rajada24"),
          "chuva_local": lambda c: c.startswith("ch_pelotas") or c in ("ch_max24", "temp24", "ur24", "et0_7d", "solo_pelotas"),
          "montante": lambda c: (c.startswith("ch_") and not c.startswith("ch_pelotas") and c != "ch_max24") or c in ("solo_piratini", "solo_mirim"), "previsto": lambda c: c.startswith("f_")}
CONJ = {"nivel": ["nivel"], "nivel+vento": ["nivel", "vento"], "nivel+chuva_local": ["nivel", "chuva_local"], "nivel+montante": ["nivel", "montante"],
        "tudo_sem_previsao": ["nivel", "vento", "chuva_local", "montante"], "tudo": ["nivel", "vento", "chuva_local", "montante", "previsto"]}


def colunas(X, conj): return [c for c in X if any(GRUPOS[g](c) for g in CONJ[conj])]


def ridge(alpha=300.): return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), Ridge(alpha))


HP = dict(max_iter=250, learning_rate=.04, max_leaf_nodes=12, min_samples_leaf=150, l2_regularization=10., max_features=.4)
def hgb(q=None, hp=HP, seed=0):
    return HGB(loss="quantile" if q else "absolute_error", quantile=q, early_stopping=False, random_state=seed, **hp) if q else HGB(loss="squared_error", early_stopping=False, random_state=seed, **hp)


def xh(b, h, fonte="F"):
    return pd.concat([b["X"].reset_index(drop=True), futuro_tab(b[fonte], h)], axis=1)


def mascaras(t, h, ini, fim):
    """Treino termina quando o ALVO ainda é anterior ao início da avaliação (sem sobreposição)."""
    d = pd.Timedelta(hours=h); return (t + d < pd.Timestamp(ini)), (t >= pd.Timestamp(ini)) & (t + d < pd.Timestamp(fim))


def comparar_tabulares(B):
    b = B["eclusa"]; t = b["t"]; linhas = []
    for h in H:
        X = xh(b, h); y = b["Y"][h].values; n0 = b["X"].n0.values
        for i, (a, f) in enumerate(DOBRAS):
            tr, va = mascaras(t, h, a, f); tr &= np.isfinite(y); va &= np.isfinite(y); tr &= (np.arange(len(t)) % 2 == 0); ob = y[va] + n0[va]
            P = {"persistencia": np.zeros(va.sum()), "tendencia_amortecida": b["X"].d24.fillna(0).values[va] / 24 * 12 * (1 - np.exp(-h / 12))}
            for cj in CONJ:
                c = colunas(X, cj)
                P["ridge|" + cj] = ridge().fit(X.loc[tr, c], y[tr]).predict(X.loc[va, c])
                P["hgb|" + cj] = hgb().fit(X.loc[tr, c], y[tr]).predict(X.loc[va, c])
            for m, p in P.items(): linhas.append(dict(h=h, dobra=i, modelo=m, **metricas(ob, p + n0[va])))
        print("h", h, flush=True)
    d = pd.DataFrame(linhas); d.to_csv(EXP / "a_tabulares_dobras.csv", index=False); return d


if __name__ == "__main__":
    t0 = time.time(); B, met, prev = montar(); print("dados", round(time.time() - t0), "s", {k: len(v["t"]) for k, v in B.items()}, flush=True)
    d = comparar_tabulares(B)
    print(d.pivot_table(index="modelo", columns="h", values="MAE_cm").round(2).to_string()); print("tempo", round(time.time() - t0))
