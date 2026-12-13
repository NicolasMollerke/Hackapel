"""Módulo A, redes: codificador do passado (7 dias) + decodificador das condições previstas. LSTM, GRU e TCN com perda quantílica."""
import math
from modulo_a import *
import torch, torch.nn as nn
torch.set_num_threads(4)
PAS = ["u_patos_sul", "v_patos_sul", "u_oceano", "v_oceano", "u_pelotas", "v_pelotas", "pr_oceano", "chuva_pelotas", "chuva_piratini", "chuva_mirim", "chuva_camaqua", "chuva_jacui"]
HN = [h for h in H if h >= 3]; PASSO = 3


def sequencias(b, met):
    """Passado em blocos de 3 h: nível relativo a n0 + máscara + meteorologia. Futuro em blocos de 3 h."""
    s = b["s"].ffill(limit=3).reindex(pd.date_range(b["s"].index[0] - pd.Timedelta(days=8), b["s"].index[-1], freq="h"))
    a = np.column_stack([s.values, met[PAS].reindex(s.index).values]).astype("float32")
    pos = s.index.get_indexer(b["t"]); idx = pos[:, None] + np.arange(-167, 1)[None]
    w = a[np.clip(idx, 0, None)]; n0 = b["X"].n0.values.astype("float32")
    nv = w[:, :, 0] - n0[:, None]; m = np.isfinite(nv)
    P = np.concatenate([np.nan_to_num(nv)[..., None], m[..., None], np.nan_to_num(w[:, :, 1:])], 2).reshape(len(pos), 56, 3, -1)
    P = np.concatenate([P[:, :, -1, :1], P[:, :, :, 1:].mean(2)], 2)
    F = b["F"].reshape(len(pos), 56, 3, -1).mean(2)
    return P.astype("float32"), F.astype("float32")


class TCN(nn.Module):
    def __init__(s, i, d, n, drop):
        super().__init__(); s.c = nn.ModuleList(nn.Conv1d(i if k == 0 else d, d, 3, dilation=2**k, padding=2 * 2**k) for k in range(n)); s.d = nn.Dropout(drop)
        s.r = nn.Conv1d(i, d, 1)
    def forward(s, x):
        x = x.transpose(1, 2); y = s.r(x); z = x
        for k, c in enumerate(s.c): z = s.d(torch.relu(c(z)[..., :x.shape[-1]])) + (z if k else y)
        return z.transpose(1, 2)


class Rede(nn.Module):
    def __init__(s, np_, nf, ns, tipo="gru", d=48, n=1, drop=.2):
        super().__init__(); s.tipo = tipo
        s.est = nn.Sequential(nn.Linear(ns, d), nn.SiLU(), nn.Dropout(drop))
        if tipo == "tcn": s.enc, s.dec = TCN(np_, d, 4, drop), TCN(nf + 2 * d, d, 5, drop)
        else:
            R = nn.GRU if tipo == "gru" else nn.LSTM
            s.enc, s.dec = R(np_, d, n, batch_first=True, dropout=drop if n > 1 else 0), R(nf + 2 * d, d, n, batch_first=True, dropout=drop if n > 1 else 0)
        s.drop = nn.Dropout(drop); s.out = nn.Linear(d, 3)
        s.register_buffer("k", torch.tensor([h // PASSO - 1 for h in HN]))
    def forward(s, P, F, E):
        e = s.est(E); h = s.enc(P); h = h if s.tipo == "tcn" else h[0]
        c = torch.cat([F, h[:, -1:].expand(-1, 56, -1), e[:, None].expand(-1, 56, -1)], 2)
        o = s.dec(c); o = o if s.tipo == "tcn" else o[0]                    # passo j só vê condições até j (causal)
        q = s.out(s.drop(o[:, s.k])); m = q[..., 1:2]
        return torch.cat([m - nn.functional.softplus(q[..., :1]), m, m + nn.functional.softplus(q[..., 2:])], 2)


def pinball(p, y, w):
    q = torch.tensor(Q, device=p.device); e = y[..., None] - p
    l = torch.maximum(q * e, (q - 1) * e).mean(2); k = torch.isfinite(l) & w
    return l[k].mean()


def treinar_rede(P, F, E, Y, tr, va, hp, seed=0, epocas=40, pac=6, disp="cpu"):
    """tr/va: máscaras (amostra x horizonte). Parada antecipada na VALIDAÇÃO INTERNA; devolve função de previsão."""
    torch.manual_seed(seed); np.random.seed(seed)
    lt = tr.any(1); mP, sP = P[lt].mean((0, 1)), P[lt].std((0, 1)) + 1e-3; mF, sF = np.nanmean(F[lt], (0, 1)), np.nanstd(F[lt], (0, 1)) + 1e-3
    mE, sE = np.nanmean(E[lt], 0), np.nanstd(E[lt], 0) + 1e-3; sY = np.array([np.nanstd(np.where(tr[:, j], Y[:, j], np.nan)) for j in range(Y.shape[1])])
    T = lambda a, m, s: torch.tensor(np.clip(np.nan_to_num((a - m) / s), -6, 6), dtype=torch.float32, device=disp)
    tp, tf, te = T(P, mP, sP), T(F, mF, sF), T(E, mE, sE); ty = torch.tensor(Y / sY, dtype=torch.float32, device=disp)
    tr_, va_ = torch.tensor(tr, device=disp), torch.tensor(va, device=disp); it, iv = np.where(lt)[0][::2], np.where(va.any(1))[0][::3]
    net = Rede(P.shape[2], F.shape[2], E.shape[1], hp["tipo"], hp["d"], hp["n"], hp["drop"]).to(disp)
    opt = torch.optim.AdamW(net.parameters(), lr=hp["lr"], weight_decay=hp["wd"]); sch = torch.optim.lr_scheduler.OneCycleLR(opt, hp["lr"], total_steps=epocas * math.ceil(len(it) / hp["bs"]))
    melhor, est, falha, hist = 9e9, None, 0, []
    for ep in range(epocas):
        net.train(); pm_ = np.random.permutation(it)
        for j in range(0, len(pm_), hp["bs"]):
            i = torch.as_tensor(pm_[j:j + hp["bs"]], device=disp); l = pinball(net(tp[i], tf[i], te[i]), ty[i], tr_[i])
            opt.zero_grad(); l.backward(); nn.utils.clip_grad_norm_(net.parameters(), 1.); opt.step(); sch.step()
        net.eval()
        with torch.no_grad(): v = float(np.mean([pinball(net(tp[i], tf[i], te[i]), ty[i], va_[i]).item() for i in torch.as_tensor(iv, device=disp).split(4096)]))
        hist.append(v)
        if v < melhor - 1e-4: melhor, est, falha = v, {k: x.detach().clone() for k, x in net.state_dict().items()}, 0
        else:
            falha += 1
            if falha >= pac: break
    net.load_state_dict(est); net.eval()
    def prever(P, F, E):
        with torch.no_grad():
            a, b, c = T(P, mP, sP), T(F, mF, sF), T(E, mE, sE); return torch.cat([net(a[i], b[i], c[i]) for i in torch.arange(len(a), device=disp).split(4096)]).cpu().numpy() * sY[None, :, None]
    return prever, dict(melhor=melhor, epocas=len(hist), hist=hist, estado=dict(pesos=est, norm=[x.tolist() for x in (mP, sP, mF, sF, mE, sE, sY)], hp=hp, n=(P.shape[2], F.shape[2], E.shape[1])))


def masc_rede(t, Y, a, f):
    tr = np.column_stack([mascaras(t, h, a, f)[0] for h in HN]) & np.isfinite(Y); va = np.column_stack([mascaras(t, h, a, f)[1] for h in HN]) & np.isfinite(Y); return tr, va


def interna(t, tr, dias=120):
    """Últimos dias do treino viram validação interna da parada antecipada (a dobra de avaliação não é vista)."""
    ult = t[tr.any(1)][-1]; c = ult - pd.Timedelta(days=dias); v = tr & (t >= c)[:, None]; return tr & (t < c - pd.Timedelta(days=7))[:, None], v


def mae_dobras(P, F, E, Y, t, hp, disp="cpu", seed=0):
    o = []
    for a, f in DOBRAS:
        tr, va = masc_rede(t, Y, a, f); ti, vi = interna(t, tr); pr, _ = treinar_rede(P, F, E, Y, ti, vi, hp, seed, disp=disp)
        l = va.any(1); e = np.abs(pr(P[l], F[l], E[l])[..., 1] - Y[l]); o.append([100 * np.nanmean(np.where(va[l][:, j], e[:, j], np.nan)) for j in range(len(HN))])
    return np.array(o)


if __name__ == "__main__":
    import optuna; optuna.logging.set_verbosity(optuna.logging.WARNING)
    B, met, prev = montar(); b = B["eclusa"]; P, F = sequencias(b, met); c = colunas(b["X"], "tudo_sem_previsao"); E = b["X"][c].values.astype("float32"); Y = b["Y"][HN].values; t = b["t"]
    base = dict(tipo="gru", d=48, n=1, drop=.2, lr=3e-3, wd=1e-2, bs=256)
    tr, va = masc_rede(t, Y, *DOBRAS[0]); ti, vi = interna(t, tr)
    for disp in ["cpu"] + (["mps"] if torch.backends.mps.is_available() else []):
        t0 = time.time(); treinar_rede(P, F, E, Y, ti, vi, base, epocas=2, disp=disp); print("2 épocas", disp, round(time.time() - t0, 1), "s", flush=True)
    disp = sys.argv[1] if len(sys.argv) > 1 else "cpu"; linhas = []; ref = np.array([1.] * len(HN)); t0 = time.time()
    per = np.array([[100 * np.nanmean(np.abs(Y[:, j][masc_rede(t, Y, a, f)[1][:, j]])) for j in range(len(HN))] for a, f in DOBRAS])
    def obj(tr_):
        hp = dict(tipo=tr_.suggest_categorical("tipo", ["gru", "lstm", "tcn"]), d=tr_.suggest_categorical("d", [24, 48, 96]), n=tr_.suggest_int("n", 1, 2), drop=tr_.suggest_float("drop", .1, .5),
                  lr=tr_.suggest_float("lr", 5e-4, 8e-3, log=True), wd=tr_.suggest_float("wd", 1e-4, 1e-1, log=True), bs=tr_.suggest_categorical("bs", [128, 256, 512]))
        m = mae_dobras(P, F, E, Y, t, hp, "mps" if hp["tipo"] == "tcn" and torch.backends.mps.is_available() else "cpu"); sk = (m / per).mean(); linhas.append(dict(**hp, erro_relativo=sk, **{f"MAE_{h}h": v for h, v in zip(HN, m.mean(0))}, seg=round(time.time() - t0)))
        pd.DataFrame(linhas).to_csv(EXP / "a_optuna_redes.csv", index=False); print(tr_.number, hp["tipo"], hp["d"], round(sk, 3), m.mean(0).round(1), round(time.time() - t0), "s", flush=True); return sk
    st = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(seed=3)); st.enqueue_trial({k: v for k, v in base.items()}); st.enqueue_trial({**base, "tipo": "lstm"}); st.enqueue_trial({**base, "tipo": "tcn"})
    st.optimize(obj, n_trials=30, timeout=int(sys.argv[2]) if len(sys.argv) > 2 else 1500); (EXP / "a_melhor_rede.json").write_text(json.dumps(dict(hp={**st.best_params}, erro_relativo=st.best_value))); print("MELHOR", st.best_params, st.best_value)
