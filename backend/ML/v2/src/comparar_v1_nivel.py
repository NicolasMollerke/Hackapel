"""Mesmas horas e mesma régua (Porto 2024): v1 x v2 x persistência. O v1 treinou no começo de 2024; o v2 só até mar/2022 e na Eclusa."""
import pandas as pd, sys
from comum import *
v1 = pd.read_csv(Path(sys.argv[1]) if len(sys.argv) > 1 else ML.parents[2] / "jupyter/saida/validacao/teste_canal.csv"); v1["inicio"] = pd.to_datetime(v1.inicio); v1["inicio"] = v1.inicio.dt.tz_localize(None) if v1.inicio.dt.tz is not None else v1.inicio
p = pd.read_parquet(PROC / "a_teste_previsoes.parquet"); p = p[p.teste.str.startswith("Porto")]; m = v1.merge(p, left_on=["inicio", "h"], right_on=["emissao", "h"]); m = m[(m.observado_m - m.obs).abs() < .02]; L = []
for h, g in m.groupby("h"): L.append(dict(h=h, n=len(g), n_v1=int((v1.h == h).sum()), inicio=g.inicio.min(), fim=g.inicio.max(), **{f"MAE_{k}_cm": 100 * (g[c] - g.obs).abs().mean() for k, c in (("persistencia", "persistencia_m"), ("v1", "estimado_m"), ("v2", "prev"))}))
t = pd.DataFrame(L); t.to_csv(COMP / "nivel_v1_x_v2.csv", index=False); print(t.round(2).to_string())
