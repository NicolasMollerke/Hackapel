"""Classifica cada horizonte com regra fixa a partir do teste final. O texto vai para o painel e o mapa."""
import joblib
from comum import *
import json
r = pd.read_csv(MET / "a_teste_final.csv"); r = r[r.tempo == "previsão arquivada"]; o = {}; det = {}
for h, g in r.groupby("h"):
    v = lambda p, m, c: g[(g.periodo == p) & (g.modelo == m)][c].values
    gt, ga = v("tudo", "v2", "MAE_cm") / v("tudo", "persistencia", "MAE_cm"), v("nível >= 1,8 m", "v2", "MAE_cm") / v("nível >= 1,8 m", "persistencia", "MAE_cm"); cob = v("nível >= 1,8 m", "v2", "cobertura90").min(); det[int(h)] = dict(razao_geral=gt.round(2).tolist(), razao_cheia=ga.round(2).tolist(), cobertura_minima_em_cheia=round(float(cob), 2))
    o[int(h)] = ("não confiável em cheia: intervalo falhou no teste" if cob < .7 else "usar com cautela em cheia: intervalo cobriu menos que o prometido" if cob < .8 else "erro baixo, mas não melhor que repetir a leitura atual" if gt.max() > .97 else "validado em 2 eventos não vistos; ganho sobre a persistência" if ga.max() <= 1 else "melhor no geral; na cheia de 2026 não superou a persistência")
M = joblib.load(MODELOS / "nivel_canal_v2.joblib"); (V2 / "config/horizontes.json").write_text(json.dumps(dict(regra="src/horizontes.py", horizontes=o, detalhe=det, mae_validacao_cm=M["mae_cm"]), ensure_ascii=False, indent=1)); print(json.dumps(dict(o=o, d=det), ensure_ascii=False, indent=0))
