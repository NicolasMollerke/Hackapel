"""Junta as métricas em resultados/metricas_modelos.csv e desenha as figuras (só dados medidos)."""
from comum import *
import json, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
FIG = COMP / "figuras"; FIG.mkdir(exist_ok=True); AZ, LA, VE, CZ = "#257de0", "#f47230", "#00b894", "#8a8a8a"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#e6e6e6", "axes.axisbelow": True, "figure.facecolor": "white", "savefig.bbox": "tight", "savefig.dpi": 140, "lines.linewidth": 2})


def tabela_():
    L = []; a = pd.read_csv(MET / "a_teste_final.csv")
    for r in a.to_dict("records"): L.append(dict(modulo="A nível horário", teste=r["teste"] + " | " + r["periodo"] + " | " + r["tempo"], modelo=r["modelo"], horizonte_h=r["h"], n=r["n"], **{k: r[k] for k in ("MAE_cm", "RMSE_cm", "NSE", "KGE", "vies_cm", "erro_pico_cm", "erro_hora_pico_h", "cobertura90", "largura_cm")}))
    for r in pd.read_csv(COMP / "a_dobras.csv").to_dict("records"): L.append(dict(modulo="A nível horário", teste="validação progressiva (3 dobras, usada para escolher)", modelo=r["modelo"], horizonte_h=r["h"], MAE_cm=r["MAE_cm"]))
    for arq, mod, te in (("ablacao_completa.csv", "B domicílios 2024", "blocos de 1,8 km fora da dobra"), ("eventos_satelite.csv", "B área, entre eventos", None), ("cenarios_2024_domicilios.csv", "C/D cenários, pico 2024", None)):
        for r in pd.read_csv(COMP / arq).to_dict("records"): L.append(dict(modulo=mod, teste=te or r.get("teste") or r.get("agua"), modelo=r.get("modelo") or "cenário " + r["cenario"], **{k: r.get(k) for k in ("AP", "ROC_AUC", "precisao", "recall", "F1", "IoU", "Brier", "ECE", "taxa_FN", "taxa_FP", "previstos", "corretos", "falsos_alarmes", "nao_identificados")}))
    for r in pd.read_csv(COMP / "cenarios_2024_area.csv").to_dict("records"): L.append(dict(modulo="C/D área, pico 2024", teste=f"{r['mapa']} | {r['agua']}", modelo="cenário " + r["cenario"] if len(r["cenario"]) == 1 else r["cenario"], precisao=r["precisao"], recall=r["recall"], IoU=r["IoU"], area_prevista_km2=r["previsto_km2"], area_observada_km2=r["observado_km2"]))
    t = pd.DataFrame(L); t.round(4).to_csv(V2 / "resultados/metricas_modelos.csv", index=False); return t


def figuras():
    a = pd.read_csv(MET / "a_teste_final.csv"); a = a[(a.tempo == "previsão arquivada") & (a.periodo != "tudo") & (a.h > 1)]; f, ax = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
    for x, (t, g) in zip(ax, a.groupby("teste")):
        hs = sorted(g.h.unique())
        for m, c, n in (("persistencia", CZ, "Repetir a leitura atual"), ("v2", AZ, "Modelo v2")): k = g[g.modelo == m].sort_values("h"); x.plot(range(len(hs)), k.MAE_cm, "o-", color=c, label=n, ms=6)
        x.set_xticks(range(len(hs)), [f"{h} h" if h < 72 else f"{h//24} d" for h in hs]); x.set_title(t.split(" (")[0], loc="left", fontsize=10)
    ax[0].set_ylabel("Erro médio (cm)"); ax[0].legend(frameon=False); f.suptitle("Erro com o canal em 1,8 m ou mais, em eventos que o modelo não viu", x=.07, ha="left"); f.savefig(FIG / "nivel_erro_cheia.png"); plt.close(f)
    p = pd.read_parquet(PROC / "a_teste_previsoes.parquet"); f, ax = plt.subplots(2, 1, figsize=(10, 6))
    for x, (t, g) in zip(ax, p[p.h == 48].groupby("teste")):
        g = g.assign(alvo=g.emissao + pd.Timedelta(hours=48)).sort_values("alvo"); g = g[g.alvo > "2026-08-01"] if "2026" in t.split(" (")[0] else g; g = g.set_index("alvo").resample("h").asfreq()
        x.fill_between(g.index, g.lo, g.hi, color=AZ, alpha=.2, lw=0, label="Intervalo de 90%"); x.plot(g.index, g.prev, color=AZ, label="Previsto 48 h antes"); x.plot(g.index, g.obs, color="#191919", lw=1.5, label="Medido"); x.set_title(t, loc="left", fontsize=10); x.set_ylabel("Nível (m)")
    ax[0].legend(frameon=False, ncol=3, loc="upper right"); f.tight_layout(); f.savefig(FIG / "nivel_series_48h.png"); plt.close(f)
    d = pd.read_csv(COMP / "ablacao_completa.csv").dropna(subset=["AP"]); d = d[d.tipo != "logística"]; f, x = plt.subplots(figsize=(9, 5)); x.barh(d.modelo, d.AP, color=[CZ if m.startswith(("0", "sim")) else AZ for m in d.modelo], height=.65); [x.text(v + .008, i, f"{v:.2f}".replace(".", ","), va="center") for i, v in enumerate(d.AP)]; x.invert_yaxis(); x.grid(axis="y", visible=False); x.set_xlabel("Precisão média (AP) em quarteirões não vistos, cheia de 2024. Cinza: versão anterior"); f.savefig(FIG / "ablacao_domicilios.png"); plt.close(f)
    s = pd.read_csv(COMP / "cenarios_2024_domicilios.csv"); s = s[s.agua.str.startswith("Porto")]; n = ["Simulador v1"] + [f"v2, cenário {k}" for k in s.cenario]; ac = [6946] + s.corretos.tolist(); fa = [19090] + s.falsos_alarmes.tolist(); nv = [3702] + s.nao_identificados.tolist(); f, x = plt.subplots(figsize=(9, 3.6)); L_ = np.zeros(len(n))
    for v, c, l in ((ac, AZ, "Previstos e cadastrados"), (fa, LA, "Previstos, não cadastrados"), (nv, CZ, "Cadastrados, não previstos")):
        x.barh(n, v, left=L_, color=c, label=l, height=.65, edgecolor="white", lw=2); [x.text(L_[i] + v[i] / 2, i, f"{int(v[i]):,}".replace(",", "."), ha="center", va="center", fontsize=8) for i in range(len(n)) if v[i] > 1300]; L_ += v
    x.invert_yaxis(); x.grid(axis="y", visible=False); x.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(.5, 1)); x.set_xlabel("Domicílios no pico de 2024 (régua do Porto em 3,12 m)"); f.savefig(FIG / "cenarios_2024.png"); plt.close(f)
if __name__ == "__main__": t = tabela_(); figuras(); print(len(t), "linhas"); print(t.modulo.value_counts().to_string())
