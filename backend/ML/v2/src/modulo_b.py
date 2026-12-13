"""Módulo B: onde alaga. Ablação nos MESMOS domicílios, blocos (1,8 km) e dobras do teste anterior (mare_validacao.casas)."""
import sys, time, warnings
from comum import *
from sklearn.model_selection import GroupKFold
from sklearn.ensemble import HistGradientBoostingClassifier as HC
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.metrics import average_precision_score, roc_auc_score, brier_score_loss, precision_recall_curve
warnings.filterwarnings("ignore")
PICO_MDT = 2.95      # água de 2024 no referencial do MDT: régua do Porto 3,12 - 0,17 (Laranjal 2,88 - 0,016 = 2,86)


def dados():
    c = pd.read_parquet(PROC / "casas_E.parquet"); T = np.load(PROC / "terreno_10m.npz"); p = c.pix.values
    for k in T.files: c["t_" + k] = np.where(p >= 0, T[k].ravel()[np.clip(p, 0, None)], np.nan)
    c["E2"] = c.E2.fillna(6); c["margem"] = np.clip(PICO_MDT - c.E2, -3, 2); c["prof_pot"] = np.clip(PICO_MDT - c.z2, -3, 3); c["sela2"] = np.clip(c.E2 - c.z2, 0, 3)
    c["grupo"] = (c.x // 1800) * 10000 + (c.y // 1800); return c[c.elev.notna()].reset_index(drop=True)


RELEVO = ["elev", "t_decliv", "t_curv", "t_relevo_local", "t_twi", "t_hand"]
DIQUE = ["dentro", "fora"]; HIDR = ["E2", "margem", "prof_pot", "sela2", "t_dist_agua", "t_dist_dique"]
DREN = ["t_log_ac", "t_depressao", "t_dist_canal", "t_imperm", "t_umida", "t_dens_casas"]
CONJ = {"0a v1: só cota": ["elev"], "0b v1: cota + faixas do dique": ["elev"] + DIQUE, "1 relevo": RELEVO, "2a relevo + faixas do dique": RELEVO + DIQUE,
        "2b relevo + conectividade hidráulica": RELEVO + HIDR, "2c relevo + dique + conectividade": RELEVO + DIQUE + HIDR, "3 + drenagem e uso do solo": RELEVO + DIQUE + HIDR + DREN}
MONO = {"E2": -1, "margem": 1, "prof_pot": 1, "sela2": -1}


def antigo(): return HC(max_iter=45, max_leaf_nodes=8, min_samples_leaf=120, early_stopping=False, random_state=13)
def novo(cols, seed=13): return HC(max_iter=120, learning_rate=.05, max_leaf_nodes=8, min_samples_leaf=400, l2_regularization=20, max_features=.5, early_stopping=False, random_state=seed, monotonic_cst=[MONO.get(k, 0) for k in cols])
def logit(): return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=.05, max_iter=500))


def ece(y, p, n=10):
    b = np.clip((p * n).astype(int), 0, n - 1); return sum(np.abs(y[b == i].mean() - p[b == i].mean()) * (b == i).mean() for i in range(n) if (b == i).any())


def limiar_f1(y, p):
    a, r, t = precision_recall_curve(y, p); f = 2 * a * r / np.maximum(a + r, 1e-9); return t[min(f.argmax(), len(t) - 1)]


def avaliar(y, p, dec, total_sem_cota=32):
    tp, fp, fn = (dec & y).sum(), (dec & ~y).sum(), (~dec & y).sum(); tn = (~dec & ~y).sum()
    o = dict(AP=average_precision_score(y, p), ROC_AUC=roc_auc_score(y, p), previstos=int(dec.sum()), corretos=int(tp), falsos_alarmes=int(fp), nao_identificados=int(fn), precisao=tp / max(tp + fp, 1), recall=tp / (tp + fn), F1=2 * tp / (2 * tp + fp + fn), IoU=tp / (tp + fp + fn), taxa_FN=fn / (tp + fn), taxa_FP=fp / (fp + tn))
    if p.min() >= 0 and p.max() <= 1: o |= dict(Brier=brier_score_loss(y, p), ECE=ece(y, p))
    return o


def oof(c, cols, fab, y, g, pesos=None):
    """Escore fora da dobra e decisão com limiar escolhido só em blocos de treino (validação interna por blocos)."""
    p = np.zeros(len(y)); d = np.zeros(len(y), bool); X = c[cols].astype(float).values
    for tr, va in GroupKFold(5).split(X, y, g):
        q = np.zeros(len(tr))
        for a, b in GroupKFold(3).split(tr, y[tr], g[tr]): q[b] = fab().fit(X[tr][a], y[tr][a]).predict_proba(X[tr][b])[:, 1]
        l = limiar_f1(y[tr], q); p[va] = fab().fit(X[tr], y[tr]).predict_proba(X[va])[:, 1]; d[va] = p[va] >= l
    return p, d


def bootstrap(y, pa, pb, g, n=300):
    """IC90% da diferença de AP reamostrando BLOCOS inteiros (casas vizinhas não são independentes)."""
    u, inv = np.unique(g, return_inverse=True); ix = [np.where(inv == i)[0] for i in range(len(u))]; r = np.random.default_rng(0); o = []
    for _ in range(n):
        k = np.concatenate([ix[i] for i in r.integers(0, len(u), len(u))])
        if y[k].any(): o.append(average_precision_score(y[k], pb[k]) - average_precision_score(y[k], pa[k]))
    return np.percentile(o, [5, 50, 95])


MECS = ["1 ligado ao canal/lagoa (entrada <= 2,60 m)", "2a compartimento com passagem entre 2,60 e 2,95 m", "2b depressão cercada por terreno > 2,95 m",
        "3 acima da água (2,95-6 m): chuva, drenagem ou borda do polígono", "4 terreno alto (> 6 m): só chuva/drenagem explica"]


def mecanismo(c):
    return np.select([c.z2 > 6, c.z2 > PICO_MDT, c.E2 <= 2.6, c.E2 <= PICO_MDT], [MECS[4], MECS[3], MECS[0], MECS[1]], MECS[2])


def por_mecanismo():
    """De onde vêm os acertos, os falsos alarmes do simulador v1 e as casas do cadastro que o nível do canal não explica."""
    c = dados(); z, tr, _ = grade(); m = np.load(PROC / "mapas2024.npz"); c["mecanismo"] = mecanismo(c); c["sim"] = pm.mancha(z, PICO_MDT, pm.sementes_agua(z)).ravel()[c.pix]; c["ufpel"] = m["ufpel"].ravel()[c.pix]
    c["falso"] = c.sim & ~c.cadastro; c["acerto"] = c.sim & c.cadastro
    t = c.groupby("mecanismo").agg(casas=("sim", "size"), cadastro_2024=("cadastro", "sum"), mapa_ufpel=("ufpel", "sum"), simulador_v1=("sim", "sum"), acertos_v1=("acerto", "sum"), falsos_v1=("falso", "sum"))
    t.to_csv(COMP / "mecanismos_2024.csv"); print(t.to_string()); print("falsos por cota da passagem:", c[c.falso].E2.round(2).value_counts().head(5).to_dict()); return t


def main():
    c = dados(); y = c.cadastro.values; g = c.grupo.values; L = []; P = {}; D = {}; t0 = time.time()
    z, tr, _ = grade(); sim = pm.mancha(z, PICO_MDT, pm.sementes_agua(z)).ravel()[c.pix]
    regras = {"simulador anterior (3,12 m, sem dique)": sim, "simulador anterior + máscara 'Dentro do Dique'": sim & ~c.dentro.values, "v2 física: entrada <= água, sela <= 2,60": (c.E2 <= 2.60).values & True,
              "v2 física + cota até a água fora de compartimentos": ((c.E2 <= PICO_MDT) & ~((c.sela2 > .02) & (c.E2 > 2.6))).values}
    for k, d in regras.items(): L.append(dict(modelo=k, tipo="regra física", **avaliar(y, d.astype(float), d)))
    for k, cols in CONJ.items():
        fab = antigo if k[0] == "0" else (lambda cols=cols: novo(cols)); P[k], D[k] = oof(c, cols, fab, y, g); L.append(dict(modelo=k, tipo="árvores (HGB)", **avaliar(y, P[k], D[k]))); print(k, {a: round(b, 3) for a, b in L[-1].items() if a in ("AP", "F1", "recall", "precisao", "Brier")}, round(time.time() - t0), "s", flush=True)
    for k in ("1 relevo", "2c relevo + dique + conectividade", "3 + drenagem e uso do solo"):
        n = k + " (logística)"; P[n], D[n] = oof(c, CONJ[k], logit, y, g); L.append(dict(modelo=n, tipo="logística", **avaliar(y, P[n], D[n]))); print(n, round(L[-1]["AP"], 3), flush=True)
    t = pd.DataFrame(L); t.to_csv(COMP / "ablacao_domicilios.csv", index=False); print(t.round(3).to_string()); pd.DataFrame(P).assign(y=y, grupo=g).to_parquet(PROC / "b_oof.parquet")
    ref = "0b v1: cota + faixas do dique"; b = pd.DataFrame([dict(modelo=k, contra=ref, p5=q[0], mediana=q[1], p95=q[2]) for k in P if k[0] in "123" for q in [bootstrap(y, P[ref], P[k], g)]]); b.to_csv(COMP / "ablacao_bootstrap.csv", index=False); print(b.round(3).to_string())
if __name__ == "__main__": main(); por_mecanismo()
