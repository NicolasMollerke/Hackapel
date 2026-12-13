"""Módulo B, redes: U-Net, Attention U-Net e ResUNet nas MESMAS dobras espaciais; U-Net condicionada (FiLM) pelo nível, treinada com satélite."""
from modulo_b import *
import torch, torch.nn as nn, torch.nn.functional as Fn
DISP = "mps" if torch.backends.mps.is_available() else "cpu"; torch.set_num_threads(4)


def cubo(extra=()):
    z, tr, _ = grade(); T = np.load(PROC / "terreno_10m.npz"); v = np.isfinite(z); ch = []
    E = np.nan_to_num(np.load(PROC / "E2_em10m.npy"), nan=6); E = np.where(E > 90, 6, E)
    dq = pm.ler_diques(DADOS / "validacao", "EPSG:32722"); de, fo = [raster(dq[dq.local == l], z.shape, tr) for l in ("Dentro do Dique", "Fora do Dique")]
    for k in T.files:
        x = T[k]; a, b = np.nanpercentile(x, [1, 99]); x = np.clip(x, a, b); ch.append(np.nan_to_num((x - np.nanmean(x)) / (np.nanstd(x) + 1e-6)))
    ch += [np.where(v, np.clip(PICO_MDT - E, -2, 2), -2), np.where(v, np.clip(PICO_MDT - np.nan_to_num(z, nan=9), -2, 2), -2), de * 1., fo * 1., v * 1.]
    return np.stack(ch).astype("float32"), v, E.astype("float32"), z


class Bl(nn.Module):
    def __init__(s, i, o, res=False, drop=.1):
        super().__init__(); s.f = nn.Sequential(nn.Conv2d(i, o, 3, padding=1, bias=False), nn.GroupNorm(8, o), nn.SiLU(), nn.Dropout2d(drop), nn.Conv2d(o, o, 3, padding=1, bias=False), nn.GroupNorm(8, o), nn.SiLU()); s.r = nn.Conv2d(i, o, 1) if res else None
    def forward(s, x): return s.f(x) + s.r(x) if s.r is not None else s.f(x)


class UNet(nn.Module):
    def __init__(s, ci, b=16, tipo="unet", cond=0):
        super().__init__(); r = tipo == "resunet"; d = [b, 2 * b, 4 * b, 8 * b]; s.att = tipo == "attention"
        s.e = nn.ModuleList([Bl(ci, d[0], r), Bl(d[0], d[1], r), Bl(d[1], d[2], r), Bl(d[2], d[3], r, .3)]); s.u = nn.ModuleList([nn.ConvTranspose2d(d[k + 1], d[k], 2, 2) for k in (2, 1, 0)]); s.d = nn.ModuleList([Bl(2 * d[k], d[k], r) for k in (2, 1, 0)])
        if s.att: s.g = nn.ModuleList([nn.Sequential(nn.Conv2d(2 * d[k], d[k] // 2, 1), nn.SiLU(), nn.Conv2d(d[k] // 2, 1, 1), nn.Sigmoid()) for k in (2, 1, 0)])
        s.film = nn.Sequential(nn.Linear(cond, 32), nn.SiLU(), nn.Linear(32, 2 * d[3])) if cond else None; s.o = nn.Conv2d(d[0], 1, 1)
    def forward(s, x, c=None):
        h = []
        for k, e in enumerate(s.e): x = e(x if k == 0 else Fn.max_pool2d(x, 2)); h.append(x)
        if s.film is not None: a, b = s.film(c).chunk(2, 1); x = x * (1 + a[..., None, None]) + b[..., None, None]
        for k in range(3):
            x = s.u[k](x); y = h[2 - k]; y = y * s.g[k](torch.cat([x, y], 1)) if s.att else y; x = s.d[k](torch.cat([x, y], 1))
        return s.o(x)[:, 0]


def perda(l, y, m, tipo="bce_dice"):
    p = torch.sigmoid(l); n = m.sum().clamp(min=1); b = Fn.binary_cross_entropy_with_logits(l, y, reduction="none")
    if tipo == "focal": return ((1 - torch.where(y > .5, p, 1 - p))**2 * b * m).sum() / n * 4
    return (b * m).sum() / n + 1 - (2 * (p * y * m).sum() + 1) / ((p * m).sum() + (y * m).sum() + 1)


def blocos(shape, tr):
    r, k = np.indices(shape); x, y = tr.c + (k + .5) * tr.a, tr.f + (r + .5) * tr.e; return ((x // 1800) * 10000 + (y // 1800)).astype("int64")


def prever(net, X, c=None, J=256, B=64):
    """Janelas com sobreposição; usa só o miolo."""
    H, W = X.shape[1:]; o = np.zeros((H, W), "float32"); Z = np.pad(X, ((0, 0), (B, J), (B, J)), mode="reflect"); net.eval(); pos = [(i, j) for i in range(0, H, J - 2 * B) for j in range(0, W, J - 2 * B)]
    with torch.no_grad():
        for s in range(0, len(pos), 8):
            q = pos[s:s + 8]; t = torch.tensor(np.stack([Z[:, i:i + J, j:j + J] for i, j in q]), device=DISP); p = torch.sigmoid(net(t, None if c is None else c.expand(len(q), -1))).cpu().numpy()
            for (i, j), a in zip(q, p): m = a[B:J - B, B:J - B]; h, w = min(m.shape[0], H - i), min(m.shape[1], W - j); o[i:i + h, j:j + w] = m[:h, :w]
    return o


def treinar(X, Y, Mtr, Mva, tipo, loss, passos=500, lr=2e-3, wd=1e-2, b=16, seed=0, J=128, bs=12, aval=50, pac=4):
    torch.manual_seed(seed); r = np.random.default_rng(seed); net = UNet(X.shape[0], b, tipo).to(DISP); opt = torch.optim.AdamW(net.parameters(), lr, weight_decay=wd); sc = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=passos)
    pos, qq = np.argwhere(Mtr & Y), np.argwhere(Mtr & (X[0] < 0)); melhor, est, f = -1, None, 0
    for it in range(passos):
        net.train(); c = np.concatenate([pos[r.integers(len(pos), size=bs // 2)], qq[r.integers(len(qq), size=bs - bs // 2)]]) + r.integers(-40, 41, (bs, 2)); i = np.clip(c[:, 0] - J // 2, 0, X.shape[1] - J); j = np.clip(c[:, 1] - J // 2, 0, X.shape[2] - J); k = r.integers(4, size=bs)
        g = lambda A: np.stack([np.rot90(A[..., a:a + J, b_:b_ + J], k_, (-2, -1)) for a, b_, k_ in zip(i, j, k)]).astype("float32")
        l = perda(net(torch.tensor(g(X), device=DISP)), torch.tensor(g(Y), device=DISP), torch.tensor(g(Mtr), device=DISP), loss); opt.zero_grad(); l.backward(); nn.utils.clip_grad_norm_(net.parameters(), 1.); opt.step(); sc.step()
        if (it + 1) % aval == 0:
            p = prever(net, X); q = average_precision_score(Y[Mva], p[Mva])
            if q > melhor: melhor, est, f = q, {a: x.detach().clone() for a, x in net.state_dict().items()}, 0
            else: f += 1
            if f >= pac: break
    net.load_state_dict(est); return net, melhor, it + 1


def main():
    X, v, E, z = cubo(); _, tr, _ = grade(); G = blocos(z.shape, tr); Y = np.load(PROC / "mapas2024.npz")["prefeitura"]; c = dados(); y = c.cadastro.values; g = c.grupo.values; L = []; P = pd.read_parquet(PROC / "b_oof.parquet"); t0 = time.time()
    for tipo, loss in [("unet", "bce_dice"), ("attention", "bce_dice"), ("resunet", "bce_dice"), ("unet", "focal")]:
        p, d, t1 = np.zeros(len(y)), np.zeros(len(y), bool), time.time()
        for k, (a, b) in enumerate(GroupKFold(5).split(y, y, g)):
            gt = np.unique(g[b]); tr_g = np.setdiff1d(np.unique(G), gt); iv = np.random.default_rng(k).permutation(np.unique(g[a])); iv = iv[:len(iv) // 5]
            Mva = np.isin(G, iv) & v; Mtr = np.isin(G, np.setdiff1d(tr_g, iv)) & v; net, m, n = treinar(X, Y, Mtr, Mva, tipo, loss); q = prever(net, X); p[b] = q.ravel()[c.pix.values[b]]
            w = np.isin(g, iv); d[b] = p[b] >= limiar_f1(y[w], q.ravel()[c.pix.values[w]]); print(tipo, loss, k, round(m, 3), n, round(time.time() - t0), "s", flush=True)
        n = f"{dict(unet='U-Net', attention='Attention U-Net', resunet='ResUNet')[tipo]} ({loss})"; P[n] = p; L.append(dict(modelo=n, tipo="rede", treino_s=round(time.time() - t1), **avaliar(y, p.astype(float), d))); print(n, {a: round(float(b), 3) for a, b in L[-1].items() if a in ("AP", "F1", "recall", "precisao", "Brier")}, flush=True)
    h = "3 + drenagem e uso do solo"; P["5 híbrido (árvores + redes)"] = .5 * P[h] + .5 * P[[k for k in P if "bce_dice" in k]].mean(axis=1); q = P["5 híbrido (árvores + redes)"].values
    L.append(dict(modelo="5 híbrido (árvores + redes)", tipo="conjunto", **avaliar(y, q, q >= .5))); P.to_parquet(PROC / "b_oof.parquet"); t = pd.DataFrame(L); t.to_csv(COMP / "ablacao_redes.csv", index=False); print(t.round(3).to_string())
if __name__ == "__main__": main()
