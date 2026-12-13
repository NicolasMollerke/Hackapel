"""Módulo B, generalização entre EVENTOS: água vista por satélite em várias datas e níveis. Treina sem 2024 e testa em maio/2024, e o contrário.
É aqui que a meteorologia pode ser avaliada (num evento só ela é constante e não informa nada)."""
from modulo_b import *
import series as S
from nivel_dados import niveis


def nivel_mdt(dia):
    """Água externa no referencial do MDT e de onde veio."""
    L = S.leituras("87955000")[0].resample("D").mean(); N = niveis(); d = pd.Timestamp(dia)
    if pd.notna(L.get(d, np.nan)): return L[d] + ZERO_LARANJAL, "Laranjal (zero SGB)"
    for n, o in (("porto", DESLOC_PORTO), ("eclusa", -.08)):
        x = N[n].reindex(pd.date_range(d, d + pd.Timedelta(hours=23), freq="h")).mean()
        if pd.notna(x): return x + o, n + (" (calibrado 2024)" if n == "porto" else " (aprox. pela média contra o Laranjal)")
    return np.nan, "sem nível"


def montar(n=40000):
    z, tr, _ = grade(); T = np.load(PROC / "terreno_10m.npz"); E = np.load(PROC / "E2_em10m.npy"); E = np.where(E > 90, 6, E); met = pd.read_csv(BRUTO / "meteo/power_pelotas.csv", index_col=0, parse_dates=True).PRECTOTCORR; P = np.load(PROC / "mapas2024.npz")["dique"]; c = []; info = []
    G = {k: T[k].ravel() for k in ("decliv", "relevo_local", "twi", "hand", "depressao", "dist_canal", "dist_agua", "imperm", "umida", "dens_casas", "elev")}; r = np.random.default_rng(0)
    for f in sorted((BRUTO / "satelite/s2").glob("*.npz")):
        d = np.load(f)
        if "agua" not in d: continue
        n0, fonte = nivel_mdt(f.stem)
        if not np.isfinite(n0): continue
        ok = (d["ok"] & np.isfinite(z) & (z < 6)).ravel(); i = np.where(ok)[0]; i = r.choice(i, min(n, len(i)), replace=False); m = met.loc[:pd.Timestamp(f.stem) - pd.Timedelta(days=1)]
        q = pd.DataFrame({k: v[i] for k, v in G.items()}); q["margem"] = np.clip(n0 - E.ravel()[i], -3, 3); q["prof"] = n0 - z.ravel()[i]; q["sela"] = np.clip(E - z, 0, 3).ravel()[i]; q["ch7"], q["ch30"] = m.iloc[-7:].sum(min_count=7), m.iloc[-30:].sum(min_count=30)
        q["y"] = d["agua"].ravel()[i]; q["pix"] = i; q["dia"] = f.stem; q["marcado_dentro"] = P.ravel()[i]; c.append(q); info.append(dict(dia=f.stem, nivel_mdt=n0, fonte_nivel=fonte, valido=float(d["frac"]), agua_pct=100 * q.y.mean(), chuva7=q.ch7[0], chuva30=q.ch30[0]))
    return pd.concat(c, ignore_index=True), pd.DataFrame(info)


C4 = ["prof", "elev", "decliv", "relevo_local", "twi", "hand"]; C5 = C4 + ["margem", "sela", "dist_agua"]; C6 = C5 + ["depressao", "dist_canal", "imperm", "umida", "dens_casas"]; C7 = C6 + ["ch7", "ch30"]
CJ = {"1 relevo + nível": C4, "2 + conectividade": C5, "3 + drenagem e solo": C6, "4 + chuva": C7}


def main():
    D, I = montar(); I.to_csv(PROC / "cenas_com_nivel.csv", index=False); print(I.round(2).to_string()); R = []; y = D.y.values
    e24 = D.dia.between("2024-05-01", "2024-07-31").values; altos = D.dia.isin(I[I.nivel_mdt > 1.3].dia).values; testes = {"maio-julho/2024 (treino sem 2024)": (~e24, e24), "só 26/05/2024": (~e24, (D.dia == "2024-05-26").values), "outras cheias > 1,3 m (treino com 2024, sem elas)": (~(altos & ~e24), altos & ~e24)}
    for nt, (tr, te) in testes.items():
        if te.sum() == 0: continue
        fis = (D.margem > 0).values; base = dict(teste=nt, n=int(te.sum())); R.append({**base, "modelo": "0 física (entrada <= água)", **avaliar(y[te], fis[te].astype(float), fis[te])})
        for k, cols in CJ.items():
            mono = [dict(prof=1, margem=1, sela=-1).get(a, 0) for a in cols]; m = HC(max_iter=150, learning_rate=.06, max_leaf_nodes=10, min_samples_leaf=1500, l2_regularization=20, monotonic_cst=mono, early_stopping=False, random_state=1)
            dias = D.dia[tr].values; q = np.zeros(tr.sum()); X, Y = D.loc[tr, cols].values, y[tr]
            for a, b in GroupKFold(4).split(X, Y, dias): q[b] = m.fit(X[a], Y[a]).predict_proba(X[b])[:, 1]
            l = limiar_f1(Y, q); p = m.fit(X, Y).predict_proba(D.loc[te, cols].values)[:, 1]; R.append({**base, "modelo": k + " (árvores)", **avaliar(y[te], p, p >= l)})
        lg = logit().fit(D.loc[tr, ["margem", "prof"]].values, y[tr]); p = lg.predict_proba(D.loc[te, ["margem", "prof"]].values)[:, 1]; R.append({**base, "modelo": "logística (margem, profundidade)", **avaliar(y[te], p, p >= .5)})
    t = pd.DataFrame(R); t.to_csv(COMP / "eventos_satelite.csv", index=False); print(t[["teste", "modelo", "AP", "ROC_AUC", "F1", "IoU", "precisao", "recall", "Brier", "ECE"]].round(3).to_string())
if __name__ == "__main__": main()
