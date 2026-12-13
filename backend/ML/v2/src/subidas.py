"""O caso que mais importa: subidas rápidas. Emissões em que o nível medido subiu 20 cm ou mais até o alvo, e antecedência real para 2,10 m."""
from comum import *
p = pd.read_parquet(PROC / "a_teste_previsoes.parquet"); L = []; C = []
for (t, h), g in p.groupby(["teste", "h"]):
    s = g[g.obs - g.persistencia >= .20]
    if len(s) >= 10: L.append(dict(teste=t, h=h, n=len(s), subida_media_cm=100 * (s.obs - s.persistencia).mean(), MAE_v2_cm=100 * (s.prev - s.obs).abs().mean(), MAE_persistencia_cm=100 * (s.obs - s.persistencia).mean(), vies_v2_cm=100 * (s.prev - s.obs).mean(), medido_acima_do_intervalo=(s.obs > s.hi).mean()))
    c = g[(g.persistencia < 2.10)]; r = c.obs >= 2.10; f = c.prev >= 2.10; u = c.hi >= 2.10
    if r.sum() >= 5: C.append(dict(teste=t, h=h, cruzamentos_reais=int(r.sum()), avisados_central=float((f & r).sum() / r.sum()), avisados_limite_alto=float((u & r).sum() / r.sum()), falsos_central=int((f & ~r).sum()), falsos_limite_alto=int((u & ~r).sum())))
L, C = pd.DataFrame(L), pd.DataFrame(C); L.to_csv(MET / "a_subidas.csv", index=False); C.to_csv(MET / "a_cruzamento_210.csv", index=False); print(L.round(2).to_string()); print(C.round(2).to_string())
