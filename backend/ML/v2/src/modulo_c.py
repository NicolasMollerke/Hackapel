"""Módulo C: conectividade hidráulica em resolução fina. Para cada pixel, a menor cota externa que o alcança (nível de entrada),
deixando o próprio terreno (aterros, estradas, diques) decidir onde a água passa, em vez de uma máscara desenhada."""
import heapq, time
from comum import *
import numba as nb
from scipy import ndimage as ndi


@nb.njit(cache=True)
def minimax(z, sem, zmax):
    """Custo minimax (Dijkstra): menor cota máxima no caminho entre a água externa e cada pixel."""
    h, w = z.shape; E = np.full((h, w), np.float32(1e9)); fila = [(np.float32(0), np.int64(0))]; fila.pop()
    for i in range(h):
        for j in range(w):
            if sem[i, j] and z[i, j] < zmax: E[i, j] = z[i, j]; heapq.heappush(fila, (z[i, j], np.int64(i * w + j)))
    while fila:
        c, p = heapq.heappop(fila); i, j = p // w, p % w
        if c > E[i, j]: continue
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                a, b = i + di, j + dj
                if (di or dj) and 0 <= a < h and 0 <= b < w and z[a, b] < zmax:
                    n = max(c, z[a, b])
                    if n < E[a, b]: E[a, b] = n; heapq.heappush(fila, (n, np.int64(a * w + b)))
    return E


def externas(z, res, area_km2=.5):
    """Entradas: borda dos GRANDES vazios do MDT (canal, lagoa, fora do mosaico). Buraco pequeno não vira nascente."""
    v = ~np.isfinite(z); rot, n = ndi.label(v, np.ones((3, 3))); t = np.bincount(rot.ravel()); g = t * res * res / 1e6 >= area_km2; g[0] = False
    b = ndi.binary_dilation(g[rot], np.ones((3, 3))) & ~v; b[[0, -1]] |= ~v[[0, -1]]; b[:, [0, -1]] |= ~v[:, [0, -1]]; return b


def entrada(res, zmax=5.):
    f = PROC / f"entrada_{res}m.npz"
    if f.exists(): d = np.load(f); return d["E"], d["z"]
    t0 = time.time(); z, tr, crs = grade(res); s = externas(z, res); zz = np.where(np.isfinite(z), z, 99).astype("float32")
    E = minimax(zz, s, np.float32(zmax)); np.savez_compressed(f, E=E.astype("float32"), z=z.astype("float32")); print(f"{res} m: {z.shape} em {time.time() - t0:.0f} s", flush=True); return E, z


def para_casas(A, res, c, tr):
    r, k = np.floor((c.y - tr.f) / tr.e).astype(int).values, np.floor((c.x - tr.c) / tr.a).astype(int).values
    ok = (r >= 0) & (r < A.shape[0]) & (k >= 0) & (k < A.shape[1]); o = np.full(len(c), np.nan); o[ok] = A[r[ok], k[ok]]; return o


if __name__ == "__main__":
    c = casas(); y = c.cadastro.values; m = np.load(PROC / "mapas2024.npz"); L = []
    for res in (10, 5, 2):
        E, z = entrada(res); _, tr, _ = grade(res); e = para_casas(E, res, c, tr); c[f"E{res}"] = np.where(e > 90, np.nan, e); c[f"z{res}"] = para_casas(z, res, c, tr)
        for cota in (2.4, 2.6, 2.75, 2.86, 2.95, 3.05, 3.2, 3.4):
            a = np.nan_to_num(e, nan=99) <= cota; tp = (a & y).sum(); L.append(dict(res=res, cota=cota, casas=a.sum(), acertos=tp, precisao=tp / max(a.sum(), 1), recall=tp / y.sum(), F1=2 * tp / (a.sum() + y.sum()), dentro=(a & c.dentro).sum()))
    t = pd.DataFrame(L); t.to_csv(COMP / "conectividade_resolucao.csv", index=False); print(t.round(3).to_string()); c.to_parquet(PROC / "casas_E.parquet")
