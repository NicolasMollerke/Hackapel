"""Versão de operação do nível: a MESMA receita aprovada no teste final (mistura por horizonte escolhida na validação, com GRU), treinada até hoje.
A receita sem GRU foi testada e descartada: perdeu para a persistência em 24 h (experimentos/descartados)."""
import sys, joblib
from modulo_a_redes import *
from modulo_a_final import ajusta_tab


def escolhas():
    """Mistura, folga conformal e resíduos por horizonte, só das dobras de validação (a_oof.parquet)."""
    O = pd.read_parquet(PROC / "a_oof.parquet"); d = pd.read_csv(COMP / "a_dobras.csv"); M = d[d.escolhido].set_index("h"); o = {}
    for h, g in O.groupby("h"):
        k = M.modelo[h].split("+"); c = np.mean([g[x] for x in k], 0); s = np.maximum(np.minimum(g.lo, c) - g.y, g.y - np.maximum(g.hi, c)); o[int(h)] = dict(mistura=k, cqr=float(np.quantile(s, .9)), resid=np.quantile(g.y - c, np.linspace(.005, .995, 199)), mae=float(M.MAE_cm[h]))
    return o


def treinar(arq, log=print):
    B, met, _ = montar(); b = B["eclusa"]; t = b["t"]; Y = b["Y"]; hp = json.loads((EXP / "a_melhor_rede.json").read_text())["hp"]; esc = escolhas(); tab = {h: ajusta_tab(xh(b, h), Y[h].values, np.ones(len(t), bool)) for h in H}; log("tabulares prontos", flush=True)
    P, F = sequencias(b, met); cE = colunas(b["X"], "tudo_sem_previsao"); ti, vi = interna(t, np.isfinite(Y[HN].values)); redes = []
    for s in range(3): e = treinar_rede(P, F, b["X"][cE].values.astype("float32"), Y[HN].values, ti, vi, hp, s)[1]; redes.append({**e["estado"], "pesos": {k: v.cpu().numpy() for k, v in e["estado"]["pesos"].items()}}); log("rede", s, "épocas", e["epocas"], flush=True)
    q = b["X"].quantile([.001, .999]); joblib.dump(dict(modelos=tab, redes=redes, colunas_rede=cE, escolhas=esc, horizontes=H, mistura="; ".join(f"{h} h: {'+'.join(v['mistura'])}" for h, v in esc.items()), mae_cm={h: v["mae"] for h, v in esc.items()}, faixas=pd.DataFrame(dict(lo=q.iloc[0], hi=q.iloc[1])), treinado_ate=str(t.max())), arq, compress=3)


def prever_redes(M, P, F, E):
    """Média das redes (amostra x horizonte), com a mesma normalização do treino."""
    o = []
    for r in M["redes"]:
        hp = r["hp"]; n = Rede(*r["n"], hp["tipo"], hp["d"], hp["n"], hp["drop"]); n.load_state_dict({k: torch.tensor(v) for k, v in r["pesos"].items()}); n.eval(); mP, sP, mF, sF, mE, sE, sY = [np.array(x) for x in r["norm"]]; T = lambda a, m, s: torch.tensor(np.clip(np.nan_to_num((a - m) / s), -6, 6), dtype=torch.float32)
        with torch.no_grad(): o.append(n(T(P, mP, sP), T(F, mF, sF), T(E, mE, sE)).numpy()[..., 1] * sY)
    return np.mean(o, 0)


if __name__ == "__main__": t0 = time.time(); treinar(MODELOS / "nivel_canal_v2.joblib"); print("tempo", round(time.time() - t0), "s")
