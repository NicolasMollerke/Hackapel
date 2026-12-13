"""Módulo A2: nível diário da Lagoa dos Patos no Laranjal, 1985-2026. Cada ano é previsto só com modelos treinados até o ano anterior."""
from modulo_a import *
HD = [1, 2, 3, 5, 7]


def dados():
    N = {k: S.diaria(c)[0] for k, c in S.LAGOA.items()} | {k: S.diaria(S.RIOS[k], 3)[0] for k in ("camaqua", "jaguarao", "fragata", "arroio_pelotas", "pedro_osorio")}
    W = {}
    for p in PTS:
        d = pd.read_csv(BRUTO / f"meteo/power_{p}.csv", index_col=0, parse_dates=True); u, v = uv(d.WS10M, d.WD10M); W |= {f"u_{p}": u, f"v_{p}": v, f"chuva_{p}": d.PRECTOTCORR, f"pr_{p}": d.PS * 10}
    i = pd.date_range("1984-09-15", "2026-12-12"); return pd.DataFrame(N).reindex(i), pd.DataFrame(W).reindex(i)


def previsto_diario():
    P = previsto(); return {n: pd.concat([d.filter(like="chuva_").resample("D").sum(min_count=20), d.drop(columns=d.filter(like="chuva_")).resample("D").mean()], axis=1) for n, d in P.items()}


def tab(N, W):
    X = pd.DataFrame(index=N.index); s = N.laranjal.ffill(limit=1); X["n0"] = s
    for k in (1, 2, 3, 5, 7, 14): X[f"d{k}"] = s - s.shift(k)
    for e in ("sao_lourenco", "arambare", "rio_grande", "ipanema", "ilha_pintada", "coatis"):
        x = N[e].ffill(limit=2); X[f"x_{e}"] = x - s; X[f"xd1_{e}"] = x - x.shift(1); X[f"xd5_{e}"] = x - x.shift(5)
    for e in ("camaqua", "jaguarao", "fragata", "arroio_pelotas", "pedro_osorio"): x = N[e].ffill(limit=2); X[f"r_{e}"] = x; X[f"r3_{e}"] = x - x.shift(3)
    for p in ("patos_sul", "patos_norte", "oceano"):
        for c in "uv":
            for k in (1, 3, 7): X[f"{c}_{p}_{k}"] = W[f"{c}_{p}"].rolling(k).mean()
    for b in BACIAS:
        for k in (1, 3, 7, 15, 30): X[f"ch_{b}_{k}"] = W[f"chuva_{b}"].rolling(k).sum()
    X["pr"] = W.pr_oceano; X["sen"] = np.sin(X.index.dayofyear / 365.25 * 2 * np.pi); X["cos"] = np.cos(X.index.dayofyear / 365.25 * 2 * np.pi); return X


def fut(W, h, idx):
    """Média/soma das condições em t+1..t+h. W pode ser a observada ou {N: prevista com N dias de antecedência}."""
    L = [(W if not isinstance(W, dict) else W[l if l in (1, 2, 3, 5, 7) else (5 if l == 4 else 7)]).shift(-l).reindex(idx) for l in range(1, h + 1)]; o = {}
    for p in ("patos_sul", "oceano"):
        for c in "uv": a = np.stack([x[f"{c}_{p}"].values for x in L]); o[f"f_{c}_{p}"] = a.mean(0); o[f"f_{c}_{p}_fim"] = a[-1]
    for b in ("pelotas", "camaqua", "jacui"): o[f"f_ch_{b}"] = np.stack([x[f"chuva_{b}"].values for x in L]).sum(0)
    return pd.DataFrame(o, index=idx)


def main():
    t0 = time.time(); N, W = dados(); X = tab(N, W); G = previsto_diario(); s = N.laranjal; out = []
    for h in HD:
        Fo = fut(W, h, X.index); Fg = fut(G, h, X.index); y = s.shift(-h) - X.n0; C = {"sem previsão do tempo": X, "tempo observado (teto)": X.join(Fo)}
        for ano in range(2005, 2027):
            tr = (X.index + pd.Timedelta(days=h) < f"{ano}-01-01") & y.notna(); te = (X.index.year == ano) & X.n0.notna()
            o = pd.DataFrame(dict(emissao=X.index[te], h=h, n0=X.n0[te].values, obs=(y + X.n0)[te].values))
            o["persistencia"] = o.n0
            for nome, Z in C.items():
                A = ridge(100.).fit(Z[tr], y[tr]); M = [HGB(max_iter=200, learning_rate=.05, max_leaf_nodes=12, min_samples_leaf=60, max_features=.4, early_stopping=False, random_state=k).fit(Z[tr], y[tr]) for k in range(2)]
                a = A.predict(Z[te]); g = np.mean([m.predict(Z[te]) for m in M], 0); o["ridge|" + nome] = o.n0 + a; o["hgb|" + nome] = o.n0 + g; o["media|" + nome] = o.n0 + (a + g) / 2
                if nome.startswith("tempo") and ano >= 2024:
                    Zg = X[te].join(Fg[te]); ok = Fg[te].notna().all(axis=1).values; a = A.predict(Zg); g = np.mean([m.predict(Zg) for m in M], 0); o["media|previsão arquivada"] = np.where(ok, o.n0 + (a + g) / 2, np.nan)
            out.append(o)
        print("h", h, round(time.time() - t0), "s", flush=True)
    d = pd.concat(out); d.to_parquet(PROC / "a_lagoa_previsoes.parquet"); m = []
    per = {"2005-2026": slice(None), "nível >= 1,3 m": None, "2015": 2015, "2023": 2023, "2024": 2024, "2025": 2025, "2026": 2026}
    for (h), g in d.groupby("h"):
        for nome, k in per.items():
            q = g[g.obs >= 1.3] if k is None else (g if isinstance(k, slice) else g[g.emissao.dt.year == k])
            for c in g.columns[4:]:
                r = metricas(q.obs.values, q[c].values.astype(float)); 
                if r: m.append(dict(h_dias=h, periodo=nome, modelo=c, **r))
    m = pd.DataFrame(m); m.to_csv(MET / "a_lagoa.csv", index=False)
    print(m[m.periodo.isin(["2005-2026", "nível >= 1,3 m"])].pivot_table(index=["periodo", "modelo"], columns="h_dias", values="MAE_cm").round(1).to_string())
    print(m[(m.h_dias == 3)].pivot_table(index="modelo", columns="periodo", values="MAE_cm").round(1).to_string())
if __name__ == "__main__": main()
