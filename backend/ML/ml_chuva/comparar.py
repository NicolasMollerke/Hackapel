"""Compara um GeoJSON de previsão com os blocos realmente alagados no pico (25/05).
Uso: python3 comparar.py previsao_enchente_2024-05-24_h1.geojson [limiar]"""
import sys, json, joblib, numpy as np
from sklearn.metrics import roc_auc_score, average_precision_score

arq = sys.argv[1]
limiar = float(sys.argv[2]) if len(sys.argv) > 2 else 0.45
df = joblib.load("modelo_enchente_pelotas.joblib")["df_blocos"]
g = json.load(open(arq, encoding="utf-8"))
p = np.array([np.nan if f["properties"]["indice_risco"] is None else f["properties"]["indice_risco"]
              for f in g["features"]])
dom = ~np.isnan(p)
y = (df["n_alagado_pico"].values > 0)[dom]
s = p[dom]
pred = s >= limiar

print(f"Blocos no domínio: {dom.sum()} | alagados reais: {y.sum()} | previstos em risco (>= {limiar}): {pred.sum()}")
print(f"Acertos (previsto e real): {(pred & y).sum()} | alarmes falsos: {(pred & ~y).sum()} | perdidos: {(~pred & y).sum()}")
print(f"Precisão: {(pred & y).sum()/max(pred.sum(),1):.2f} | Cobertura (recall): {(pred & y).sum()/max(y.sum(),1):.2f}")
print(f"AUC: {roc_auc_score(y, s):.3f} | AP: {average_precision_score(y, s):.3f}")
print("Imóveis alagados reais:", int(df.loc[dom, 'n_alagado_pico'].sum()),
      "| imóveis em blocos previstos:", int(df.loc[dom, 'n_total'].values[pred].sum()))