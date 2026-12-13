"""Módulo C/D, terreno hidráulico: nível de entrada em cada estado de proteção. Guarda o pacote estático usado na previsão."""
from modulo_c import *
from modulo_b import dados
from sklearn.linear_model import LogisticRegression
LIM_DIRETO = 2.60        # até aqui a ligação com canal/lagoa é direta; acima, a água depende de passagens (aterros, diques)


def agrega(A, f):
    a = A[:9365, :15685].reshape(1873, 5, 3137, 5).transpose(0, 2, 1, 3).reshape(1873, 3137, 25); return f(a, axis=2)


def main():
    E, z = entrada(2); sela = E - np.nan_to_num(z, nan=99); comp = (sela > .02) & (E > LIM_DIRETO) & (E < 4.95) & np.isfinite(z)
    rot, _ = ndi.label(comp, np.ones((3, 3))); n = np.bincount(rot.ravel()) * 4 / 1e6; n[0] = 0; grande = n >= .02; C = grande[rot]
    zz = np.where(np.isfinite(z), z, 99).astype("float32"); Eb = minimax(np.where(C, np.float32(99), zz), externas(z, 2), np.float32(6.))   # contido: água não atravessa os compartimentos
    E, Eb = np.where(E > 90, 6, E), np.where(Eb > 90, 6.5, Eb); e10, b10, z10 = agrega(E, np.median), agrega(Eb, np.median), agrega(np.nan_to_num(z, nan=99), np.median); c10 = agrega(C.astype("uint8"), np.mean) > .5; z10[z10 > 90] = np.nan
    r10, k = ndi.label(c10, np.ones((3, 3))); a = np.bincount(r10.ravel()) * 1e-4; a[0] = 0; top = np.argsort(a)[::-1][:60]; ident = np.zeros(c10.shape, "uint8")
    for i, j in enumerate(top, 1):
        if a[j] >= .02: ident[r10 == j] = i
    np.savez_compressed(PROC / "zonas_10m.npz", aberta=e10.astype("float32"), contida=b10.astype("float32"), cota=z10.astype("float32"), comp=ident); print("compartimentos >= 2 ha:", (ident > 0).any() and ident.max(), "área km2", (ident > 0).sum() / 1e4)
    c = dados(); p = c.pix.values; b, o, co = b10.ravel()[p], e10.ravel()[p], ident.ravel()[p] > 0; y = c.cadastro.values
    for nome, e in [("contida", b), ("aberta", o)]:
        for L in (2.86, 2.95): d = e <= L; tp = (d & y).sum(); print(nome, L, "casas", d.sum(), "acertos", tp, "prec", round(tp / d.sum(), 3), "recall", round(tp / y.sum(), 3), "F1", round(2 * tp / (d.sum() + y.sum()), 3))
    d = (b <= 5) & ~co; m = LogisticRegression(C=1e4).fit((2.95 - b[d])[:, None], y[d]); print("calibração 2024 nas áreas fora de compartimento: inclinação", m.coef_[0, 0].round(2), "tau", round(1 / m.coef_[0, 0], 3), "deslocamento", round(float(m.intercept_[0] / m.coef_[0, 0]), 3), "n", d.sum())
    q = pd.cut(2.95 - b[d], [-3, -1, -.5, -.3, -.2, -.1, 0, .1, .2, .3, .5, 1, 3]); print(pd.DataFrame(dict(q=q, y=y[d])).groupby("q", observed=True).y.agg(["size", "mean"]).round(3).T.to_string()); print("dentro dos compartimentos: casas", co.sum(), "cadastro", y[co].sum(), round(y[co].mean(), 3))
if __name__ == "__main__": main()
