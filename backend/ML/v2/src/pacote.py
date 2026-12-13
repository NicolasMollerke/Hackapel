"""Leitura do pacote estático (modelos/terreno_v2.npz) em três visões: casas, mapa e infraestrutura. Sem dado municipal bruto."""
import json
from pathlib import Path
import numpy as np, pandas as pd
V2 = Path(__file__).resolve().parents[1]
MODELOS = V2 / "modelos"
DESLOC = {"porto": (-.26, -.08), "laranjal": (-.08, .05), "eclusa": (-.23, .07)}
# Faixa usada para levar a régua ao referencial do MDT. Porto: entre a calibração no mapa de 2024 (-0,17) e o zero do Laranjal (-0,26), simétrica.
# Laranjal: zero ortométrico do SGB (-0,016) +- erro do MDT. Eclusa: SEM nivelamento conhecido; média contra o Laranjal (-0,08) +- 0,15 m.


class Pacote:
    def __init__(s):
        g = np.load(MODELOS / "terreno_v2.npz"); s.g = g; s.valido = g["valido"]; s.shape = s.valido.shape
        s.arr = {k: ((g[k].astype("float32") - 1000) / 1000) for k in ("contida", "aberta", "cota")}; s.comp = g["comp"]
        s.fixo = {k: g[k] for k in ("vol", "niv", "fundo", "bacia_m2", "imperm", "bomba_m3s")}; s.cal = json.loads((MODELOS / "calibracao_mancha.json").read_text()); s.mr = json.loads((MODELOS / "microrregioes.json").read_text())
        s.casa_n, s.casa_mr, s.casa_pix = g["casa_n"].astype(float), g["casa_mr"], g["casa_pix"]
    def em(s, pix): return {k: v.ravel()[pix] for k, v in s.arr.items()} | {"comp": s.comp.ravel()[pix]} | s.fixo
    def casas(s): return s.em(s.casa_pix)
    def mapa(s): s.pix = np.flatnonzero(s.valido); return s.em(s.pix)
    def infra(s): d = pd.read_csv(MODELOS / "infraestrutura.csv"); return d, s.em(d.pix.values)
    @property
    def tr(s):
        from rasterio.transform import Affine
        return Affine(*s.g["tr"])
    @property
    def crs(s): return str(s.g["crs"])
