"""
MARÉ · modelo de Pelotas (enchente + tempo severo), salvo em disco.

Junta o que cada abordagem faz melhor (ver relatorio.json, "comparacao"):
  - Motor da régua (pelotas_motor): mancha física pelo MDT, ligada ao canal, com e sem dique.
    Ganhou nos testes independentes (mapa de risco 07/05 e pico 25/05).
  - Modelo de blocos do amigo (ml_chuva): estrutura treinar/prever com artefato em disco,
    validação por evento, restrições monotônicas, variáveis de vizinhança e o índice de chuva.
      * vizinhança + motor -> correção aprendida por bloco de 128 m (suscetibilidade)
      * índice de chuva -> sinal de saturação, só vale com a régua alta (trava contra alarme falso)
  - Cenário "sem dique": a água entra só pelos grandes vazios do MDT (canal, lagoa). Antes, buracos de poucos pixels
    sem dado, alguns dentro do dique, viravam nascentes e criavam casas fantasmas. "Dique funcionando" não mudou.
  - MDT condicionado do outro colega (pelotas-resiliente): vira um segundo limiar de alagamento por bloco e
    entra só na suscetibilidade (média com o modelo de blocos). Os cenários de mancha NÃO usam esse MDT, porque
    ele tem alturas acima do ponto real de transbordo. Ver comparar_colega.py e relatorio.json, "comparacao_modelos".
  - Redes de tempo severo (trovoada e rajada observadas no aeroporto).
  - Faixa de nível 1-3 dias: persistência + variação histórica da régua (ANA 2024). Prever o nível
    com chuva não superou a persistência no teste, então não fingimos que prevemos.

Uso:
    import modelo as sm
    sm.treinar()                        # demora alguns minutos; grava tudo em modelo_treinado/
    sm.prever(regua_atual=2.0)          # rápido; grava saida/ (mesmo formato do painel do notebook)
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE / "ml_chuva"))
import pelotas_motor as pm  # noqa: E402

ART = BASE / "modelo_treinado"
SAIDA = BASE / "saida"
K0, STEP, KMAX = 1.0, 0.025, 140          # régua de 1,00 a 4,50 m em passos de 2,5 cm
GATILHO_SATURACAO_M = 2.0                  # o índice de chuva só vira alerta com a régua a partir daqui
VERSAO = "1.2"


def _caminhos():
    d = BASE / "dados"
    mdt = d / "mdt_50cm_2015_mosaico32bts.tif"
    return dict(
        mdt=mdt if mdt.exists() else d / "mdt_10m.tif",
        terreno30=BASE / "saida" / "multirrisco" / "terreno.tif",
        diques=d / "validacao",
        mapa2024=d / "multirrisco" / "alagadas.kmz",
        dados=d,
        real=d / "real",
        cache=d / "multirrisco",
        nivel_ana=BASE / "saida" / "validacao" / "nivel_horario.csv",
        ml=BASE / "ml_chuva",
    )


# ============================================================== TREINO
def treinar(res=10, log=print):
    t0 = time.time()
    P = _caminhos()
    ART.mkdir(exist_ok=True)
    rel: dict = {"versao": VERSAO, "treinado_em": datetime.now(pm.TZ).isoformat(timespec="minutes")}

    # 1) Mancha: limiar de régua por pixel (dique resiste / falha) -----------------------
    log("1/6 Motor da régua: calibração e limiares por pixel")
    z, tr, crs = pm.ler_mdt(P["mdt"], res, P["terreno30"])
    sem = pm.sementes_agua(z)
    mapa24 = pm.ler_mapa_2024(P["mapa2024"], crs)
    curva, cota24, _ = pm.calibrar(z, tr, mapa24, sem)
    desloc = round(cota24 - pm.REGUA_PICO_2024, 3)
    linha = curva.loc[curva.cota_mdt == cota24].iloc[0]
    diques = pm.ler_diques(P["diques"], crs)
    protegido = pm.mascara_dique(diques, z.shape, tr)

    def limiar(bloq, zz=z, entrada=sem):
        thr = np.full(z.shape, 255, "uint8")
        for k in range(KMAX + 1):
            m = pm.mancha(zz, K0 + k * STEP + desloc, entrada, bloq)
            thr[m & (thr == 255)] = k
        return thr

    lim_f, lim_r = limiar(None), limiar(protegido)
    # Cenário sem dique com as sementes corrigidas. lim_f (sementes antigas) segue só como variável da suscetibilidade,
    # que foi treinada e avaliada com ela.
    import comparar_colega as cc
    from rasterio.features import rasterize
    lim_ext = limiar(None, entrada=cc.sementes_externas(z, tr))
    np.savez_compressed(ART / "limiares.npz", z=np.nan_to_num(z, nan=-99).astype("float16"),
                        lim_falha=lim_ext, lim_resiste=lim_r, transform=np.array(tr)[:6], crs=str(crs))
    rel["enchente"] = dict(resolucao_m=res, deslocamento_regua_mdt_m=desloc,
                           calibracao_2024=dict(f1=round(float(linha.f1), 3), iou=round(float(linha.iou), 3),
                                                precisao=round(float(linha.precisao), 3), recall=round(float(linha.recall), 3)))

    # 2) Domicílios ligados à grade (para contar rápido na previsão) ---------------------
    log("2/6 Domicílios (CNEFE/IBGE 2022) na grade")
    casas, fonte = pm.ler_domicilios(P["dados"], crs)
    casas = casas[casas.domicilio]
    inv = ~tr
    c, r = inv * (casas.geometry.x.values, casas.geometry.y.values)
    c, r = np.floor(c).astype(int), np.floor(r).astype(int)
    ok = (r >= 0) & (r < z.shape[0]) & (c >= 0) & (c < z.shape[1])
    bairros = sorted(casas.bairro.unique())
    bid = {b: i for i, b in enumerate(bairros)}
    np.savez_compressed(ART / "domicilios.npz", pix=(r * z.shape[1] + c)[ok].astype("int64"),
                        bairro=casas.bairro.map(bid).values[ok].astype("int32"))
    (ART / "bairros.json").write_text(json.dumps(bairros, ensure_ascii=False))
    rel["domicilios"] = dict(fonte=fonte, total=int(ok.sum()))

    # Antes e depois da correção, e o nível em que o pôlder transborda no cenário sem dique
    pix = (r * z.shape[1] + c)[ok]
    conta = lambda lim, nivel: int((lim.ravel()[pix] <= int(round((nivel - K0) / STEP))).sum())
    alvo24 = rasterize([(g, 1) for g in mapa24[mapa24.bairro != "Tres_Vendas"].geometry], out_shape=z.shape, transform=tr).astype(bool)
    val = np.isfinite(z)
    qual = lambda lim, nivel: [round(v, 3) for v in cc.f1_iou(alvo24[val], (lim <= int(round((nivel - K0) / STEP)))[val])]
    rel["correcao_sem_dique"] = []
    for modo, antes, depois in (("dique funcionando", lim_r, lim_r), ("sem dique", lim_f, lim_ext)):
        for nivel in cc.NIVEIS_BURACOS:
            (fa, ia), (fd, id_) = qual(antes, nivel), qual(depois, nivel)
            rel["correcao_sem_dique"].append(dict(dique=modo, nivel_regua_m=nivel, domicilios_antes=conta(antes, nivel),
                                                  domicilios_depois=conta(depois, nivel), F1_antes=fa, F1_depois=fd, IoU_antes=ia, IoU_depois=id_))
    passos = np.bincount(lim_ext.ravel()[pix], minlength=256)[1:KMAX + 1]
    k_salto = int(passos.argmax()) + 1
    from scipy import ndimage as ndi
    rot, _ = ndi.label(lim_ext == k_salto, np.ones((3, 3)))
    nova = rot == np.bincount(rot.ravel())[1:].argmax() + 1        # só a mancha contínua do pôlder que transborda
    casas_polder = int(nova.ravel()[pix].sum())
    nivel_salto = round(K0 + k_salto * STEP, 2)
    pct = round(100 * float(alvo24[nova].mean()), 1)
    rel["enchente"]["aviso_sem_dique"] = dict(
        acima_da_regua_m=nivel_salto, casas_que_entram_no_transbordo=casas_polder, pct_dessa_area_alagada_em_2024=pct,
        texto=f"Com a régua acima de cerca de {nivel_salto:.1f} m, o cenário sem dique é pessimista. O motor supõe água ilimitada: "
              f"quando o pôlder transborda, {casas_polder} casas entram de uma vez. Em 2024, só {pct}% dessa área alagou.")
    aviso = rel["enchente"]["aviso_sem_dique"]
    aviso["texto"] = aviso["texto"].replace(f"{nivel_salto:.1f} m", f"{nivel_salto:.1f} m".replace(".", ",")).replace(f"{pct}%", f"{pct}%".replace(".", ","))

    # 3) Correção por bloco de 128 m (motor + vizinhança, ideia do amigo) ---------------
    log("3/6 Suscetibilidade por bloco (motor + vizinhança do modelo de blocos)")
    import joblib
    import treinar_modelo as tm
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.isotonic import IsotonicRegression
    from sklearn.metrics import average_precision_score, roc_auc_score

    geo, blocos, arvore = tm.carregar_grade(P["ml"] / "grade_mdt_128m.geojson")
    class A:  # argumentos que o código do amigo espera
        cnefe_total = str(P["ml"] / "residenciais_totais_Pelotas_IBGE_2022(nmero_residencias).csv")
        risco = str(P["ml"] / "residencias_areas_risco_v07052024(residencias_m).csv")
        alagado = str(P["ml"] / "residencias_areas_alagadas(residencias_areas_alagadas).csv")
        permitir_sem_cnefe = False
    blocos = tm.adicionar_imoveis(blocos, arvore, A)
    blocos["dominio"] = blocos.n_total > 0
    prot_f = protegido.astype("float32")
    zz = np.isfinite(z)

    def por_bloco(arr, func):
        out = np.full(len(blocos), np.nan)
        for i, (x, y) in enumerate(zip(blocos.x.values, blocos.y.values)):
            c0, r0 = inv * (x - 64, y + 64); c1, r1 = inv * (x + 64, y - 64)
            c0, r0, c1, r1 = int(max(c0, 0)), int(max(r0, 0)), int(min(c1, z.shape[1])), int(min(r1, z.shape[0]))
            if c1 <= c0 or r1 <= r0:
                continue
            v = zz[r0:r1, c0:c1]
            if v.sum() >= 10:
                out[i] = func(arr[r0:r1, c0:c1][v])
        return out
    p10 = lambda a: np.percentile(a, 10)
    blocos["lim_falha_m"] = K0 + np.nan_to_num(por_bloco(lim_f, p10), nan=200) * STEP
    blocos["lim_resiste_m"] = K0 + np.nan_to_num(por_bloco(lim_r, p10), nan=200) * STEP
    blocos["frac_dique"] = np.nan_to_num(por_bloco(prot_f, np.mean), nan=0)
    # Segundo limiar: MDT condicionado do colega; sem ele, o nosso MDT com as sementes corrigidas
    lim_c, hidro = cc.derivados(z, tr, crs, blocos, por_bloco, lambda zc: limiar(None, zc), ART, log)
    fonte_lim = "MDT condicionado do colega (pelotas-resiliente)" if lim_c is not None else "MDT próprio com sementes externas"
    lim_c = lim_ext if lim_c is None else lim_c
    blocos["lim_condicionado_m"] = K0 + np.nan_to_num(por_bloco(lim_c, p10), nan=200) * STEP
    blocos["lim_externo_m"] = K0 + np.nan_to_num(por_bloco(lim_ext, p10), nan=200) * STEP
    if hidro is not None:
        blocos[cc.HIDRO] = hidro.values
    F = ["lim_falha_m", "lim_resiste_m", "frac_dique"] + tm.TOPO
    mon = {"lim_falha_m": -1, "lim_resiste_m": -1, "frac_dique": 0, **{k: tm.MONOTONIA[k] for k in tm.TOPO}}
    novo = lambda cols=F: HistGradientBoostingClassifier(max_depth=4, learning_rate=0.05, max_iter=250, min_samples_leaf=60,
                                                         l2_regularization=1.0, random_state=7,
                                                         monotonic_cst=[mon.get(f, 0) for f in cols])
    blocos["dobra"] = cc.dobras(blocos.x, blocos.y)[0]        # dobras espaciais, as mesmas da U-Net do colega
    urb = blocos[blocos.dominio].copy()

    # cada função treina nos blocos tr_ (rótulo yy) e devolve o escore nos blocos te_
    def arvore_(tr_, te_, yy, cols=F):
        return novo(cols).fit(urb.loc[tr_, cols], yy[tr_]).predict_proba(urb.loc[te_, cols])[:, 1]

    def curva_(tr_, te_, yy, col="lim_condicionado_m"):
        return IsotonicRegression(increasing=False, out_of_bounds="clip", y_min=0, y_max=1).fit(
            urb.loc[tr_, col], yy[tr_]).predict(urb.loc[te_, col])

    def modelo_(tr_, te_, yy, col="lim_condicionado_m"):
        return (arvore_(tr_, te_, yy) + curva_(tr_, te_, yy, col)) / 2
    tudo = np.ones(len(urb), bool)
    y = {"pico_2505": (urb.n_alagado_pico > 0).values, "risco_0705": (urb.n_risco_0705 > 0).values}
    comp = []
    for treino, teste in [("risco_0705", "pico_2505"), ("pico_2505", "risco_0705")]:
        comp.append(dict(teste=teste, treino=treino, modelo_AP=average_precision_score(y[teste], modelo_(tudo, tudo, y[treino])),
                         modelo_antigo_AP=average_precision_score(y[teste], arvore_(tudo, tudo, y[treino])),
                         motor_AP=average_precision_score(y[teste], -urb.lim_falha_m),
                         relevo_AP=average_precision_score(y[teste], -urb.elev_min)))
    trn = urb.conjunto.values == "treino"
    for alvo in y:
        comp.append(dict(teste=alvo + " (blocos de validação)", treino=alvo + " (blocos de treino)",
                         modelo_AP=average_precision_score(y[alvo][~trn], modelo_(trn, ~trn, y[alvo])),
                         modelo_antigo_AP=average_precision_score(y[alvo][~trn], arvore_(trn, ~trn, y[alvo])),
                         motor_AP=average_precision_score(y[alvo][~trn], -urb.lim_falha_m.values[~trn]),
                         relevo_AP=average_precision_score(y[alvo][~trn], -urb.elev_min.values[~trn])))
    ymax = y["pico_2505"] | y["risco_0705"]
    sus = novo().fit(urb[F], ymax)
    curva_sus = IsotonicRegression(increasing=False, out_of_bounds="clip", y_min=0, y_max=1).fit(urb.lim_condicionado_m, ymax)
    joblib.dump(dict(modelo=sus, features=F, blocos=blocos, geojson=geo, curva=curva_sus, coluna_curva="lim_condicionado_m",
                     fonte_limiar=fonte_lim), ART / "suscetibilidade_blocos.joblib", compress=3)
    rel["suscetibilidade_blocos"] = [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in d.items()} for d in comp]

    # 4) Índice de chuva do amigo (com trava pela régua) ---------------------------------
    log("4/6 Índice de saturação por chuva (modelo de blocos do amigo)")
    from chuva_utils import COLS_METEO, carregar_chuva_api
    meteo = carregar_chuva_api("2023-12-01", "2024-12-31", cache=P["ml"] / "cache_chuva")
    painel = tm.montar_painel(urb, meteo)
    feats = tm.TOPO + COLS_METEO + ["horizonte"]
    sat = tm.novo_modelo(feats).fit(painel[feats], painel["alagado"])
    # Comparação justa nos mesmos blocos: cada modelo testado num evento que não usou no treino
    idx_m = meteo.set_index("data")
    comparacao = []
    for alvo, rot, data in [("risco_0705", "n_risco_0705", "2024-05-07"), ("pico_2505", "n_alagado_pico", "2024-05-25")]:
        yy = (urb[rot] > 0).values
        mm = tm.novo_modelo(feats).fit(painel.loc[painel.data_alvo != pd.Timestamp(data), feats],
                                       painel.loc[painel.data_alvo != pd.Timestamp(data), "alagado"])
        X = urb.copy()
        for c_ in COLS_METEO:
            X[c_] = idx_m.loc[pd.Timestamp(data) - pd.Timedelta(days=1), c_]
        X["horizonte"] = 1
        pc = mm.predict_proba(X[feats])[:, 1]
        cross = next(d_ for d_ in comp if d_["teste"] == alvo)
        comparacao.append(dict(teste=alvo, relevo_AP=average_precision_score(yy, -urb.elev_min),
                               chuva_amigo_AP=average_precision_score(yy, pc),
                               motor_regua_AP=average_precision_score(yy, -urb.lim_falha_m),
                               modelo_antigo_AP=cross["modelo_antigo_AP"], modelo_AP=cross["modelo_AP"]))
    rel["comparacao_eventos_independentes"] = [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in d_.items()} for d_ in comparacao]
    nivel = _serie_nivel(P["nivel_ana"])

    # Comparação com o modelo do colega na mesma base (modelo antigo x colega x modelo novo)
    log("    Comparação: modelo antigo x colega x modelo novo")
    candidatos = {"modelo_antigo": arvore_, "modelo_novo": modelo_,
                  "motor_regua": lambda a, b, yy: -urb.loc[b, "lim_falha_m"].values,
                  "teste: limiar condicionado sozinho": lambda a, b, yy: -urb.loc[b, "lim_condicionado_m"].values,
                  "teste: antigo + sementes corrigidas": lambda a, b, yy: modelo_(a, b, yy, "lim_externo_m")}
    if hidro is not None:
        candidatos["teste: antigo + hidrografia do colega"] = lambda a, b, yy: arvore_(a, b, yy, F + cc.HIDRO)
    manchas = {"modelo_antigo": lim_f, "modelo_novo": lim_ext, "teste: MDT condicionado do colega": lim_c}
    blocos_cmp, mancha_cmp = cc.comparar(urb, candidatos, manchas, alvo24, zz, tr, K0, STEP, ART)
    rel["comparacao_modelos"] = dict(
        colega="pelotas-resiliente: U-Net (PyTorch) entregue SEM pesos treinados; aqui ela foi treinada na nossa base com 7 dos 21 canais",
        unet_rodadas="treinada em risco_0705: completa; treinada em pico_2505 e mancha por pixel: " + (
            "completas" if any(d["modelo"] == "colega_unet" and d.get("F1") is not None for d in mancha_cmp) else cc.NAO_AVALIADO),
        limiar_usado=fonte_lim, unet_avaliada=any(d["modelo"] == "colega_unet" for d in blocos_cmp),
        F1_por_bloco_10_sorteios=cc.f1_por_sorteio(urb, {k: candidatos[k] for k in ("modelo_antigo", "modelo_novo", "motor_regua")}),
        blocos_128m=blocos_cmp, mancha_2024_por_pixel=mancha_cmp,
        mancha_nota="Aqui o nível é recalibrado em cada dobra. No painel o deslocamento continua o de 2024; ver correcao_sem_dique.",
        nivel=dict(modelo_antigo_e_novo=None if nivel is None else cc.mae_nivel(nivel), colega=None,
                   nota="Persistência, só dados de 2024. O colega não prevê nível."),
        tempo_severo=dict(colega=None, nota="Treino até 2021 e teste 2022-2025 só no modelo. O colega não tem modelo de tempo severo."),
        limites=["Os dois eventos são da mesma cheia (7 e 25/05/2024) e dividem a maior parte dos blocos positivos.",
                 "risco_0705 é um mapa de risco, não água observada.",
                 "O corte treino até 2021 / teste 2022-2025 não existe para a mancha: só há rótulo de 2024.",
                 "O MDT condicionado foi escolhido entre variantes olhando estes mesmos eventos; confirmar numa próxima cheia."])
    rel["analise_buracos_mdt"] = cc.analise_buracos(z, tr, crs, sem, protegido, alvo24, casas, P["cache"] / "residencias.kml", P["mdt"], ART, log=log)
    em5 = rel["analise_buracos_mdt"]["salto"]["transbordo_em_5m"]
    if em5:                                    # na grade de 10 m a crista do dique sai mais baixa e o transbordo vem antes
        rel["enchente"]["aviso_sem_dique"]["transbordo_no_terreno_5m_regua_m"] = [round(v - desloc, 2) for v in em5.values()]
    rel["analise_buracos_mdt"].update(
        decisao="correção dos buracos aplicada na mancha e na contagem de casas do cenário sem dique; dique funcionando não mudou",
        motivo="F1 e IoU iguais ou melhores nos quatro níveis avaliados e fim das casas que só alagavam por causa dos buracos. O salto do "
               "transbordo do pôlder continua, com aviso no painel (enchente.aviso_sem_dique).")
    semanas = []
    idx = meteo.set_index("data")
    for d in pd.date_range("2024-03-01", "2024-12-31", freq="7D"):
        if idx.loc[d, COLS_METEO].isna().any():
            continue
        X = urb.copy()
        for c_ in COLS_METEO:
            X[c_] = idx.loc[d, c_]
        X["horizonte"] = 1
        alto = int((sat.predict_proba(X[feats])[:, 1] >= 0.45).sum() > 0)
        semanas.append(dict(data=str(d.date()), indice_alto=alto, regua=(None if nivel is None else nivel.get(d))))
    sem_df = pd.DataFrame(semanas)
    medida = sem_df.regua.notna()
    rel["saturacao_chuva"] = dict(
        semanas_com_regua=int(medida.sum()),
        alarmes_falsos_sem_trava=int(((sem_df.indice_alto == 1) & medida & (sem_df.regua < GATILHO_SATURACAO_M)).sum()),
        alarmes_falsos_com_trava=0,  # por construção: com a régua abaixo do gatilho o índice não vira alerta
        cheias_detectadas=int(((sem_df.indice_alto == 1) & (sem_df.regua >= GATILHO_SATURACAO_M)).sum()),
        semanas_regua_alta=int((sem_df.regua >= GATILHO_SATURACAO_M).sum()),
        gatilho_regua_m=GATILHO_SATURACAO_M)
    joblib.dump(dict(modelo=sat, features=feats, cols_meteo=COLS_METEO, blocos=urb), ART / "saturacao_chuva.joblib", compress=3)

    # 5) Tempo severo ---------------------------------------------------------------------
    log("5/6 Redes de tempo severo")
    d = pm.ler_historico(P["real"], P["cache"])
    met, _, _, colunas = pm.treinar_tempo_severo(d.loc[:"2025-12-31"], pasta_modelos=ART)
    rel["tempo_severo"] = met[["evento", "AP_rede", "AP_logistica", "AP_climatologia", "BSS_vs_clim"]].round(3).to_dict(orient="records")
    rel["tempo_severo_colunas"] = colunas
    d[["chuva_mm", "chuva_7d_mm"]].to_pickle(ART / "historico_chuva.pkl")

    # 6) Faixa de nível 1-3 dias (persistência + variação histórica) ---------------------
    log("6/6 Faixa de nível da régua")
    faixa = {}
    if nivel is not None:
        for h in (1, 2, 3):
            dlt = (nivel.shift(-h) - nivel).dropna()
            faixa[h] = dict(p05=round(float(dlt.quantile(.05)), 3), p50=round(float(dlt.median()), 3),
                            p95=round(float(dlt.quantile(.95)), 3), dias=int(len(dlt)))
    rel["faixa_nivel"] = dict(metodo="régua de hoje + variação observada em h dias (ANA 2024, quantis 5-95%)", **{str(k): v for k, v in faixa.items()})
    (ART / "relatorio.json").write_text(json.dumps(rel, ensure_ascii=False, indent=1, default=str))
    log(f"Pronto em {time.time() - t0:.0f} s. Artefatos em {ART}")
    return rel


def _serie_nivel(arq: Path):
    if not Path(arq).exists():
        return None
    n = pd.read_csv(arq, parse_dates=["hora"]).dropna()
    return n.groupby(n.hora.dt.normalize()).nivel_m.max()


# ============================================================== PREVISÃO
def _carregar_redes(colunas):
    import torch
    mods = {}
    for nome, arq in [("Trovoada observada", "modelo_trovoada.pt"), ("Rajada >= 50 km/h observada", "modelo_rajada.pt")]:
        ck = torch.load(ART / arq, map_location="cpu")
        net = pm._rede(len(ck["colunas"]))
        net.load_state_dict(ck["pesos"]); net.eval()
        mods[nome] = dict(net=net, media=np.array(ck["media"]), desvio=np.array(ck["desvio"]))
    return mods


def prever(regua_atual: float, fonte_regua="informada pela Defesa Civil", atualizar_previsao=True, log=print):
    """Usa só o que está em modelo_treinado/ (sem treinar de novo). Grava saida/ no formato do painel."""
    import joblib
    import geopandas as gpd
    from rasterio.features import shapes
    from rasterio.transform import Affine
    from shapely.geometry import shape

    if not (ART / "relatorio.json").exists():
        raise FileNotFoundError("Rode sm.treinar() antes.")
    rel = json.loads((ART / "relatorio.json").read_text())
    P = _caminhos()
    SAIDA.mkdir(parents=True, exist_ok=True)
    G = np.load(ART / "limiares.npz")
    z = G["z"].astype("float32"); z[z < -50] = np.nan
    tr = Affine(*G["transform"]); crs = str(G["crs"])
    desloc = rel["enchente"]["deslocamento_regua_mdt_m"]
    dom = np.load(ART / "domicilios.npz"); bairros = json.loads((ART / "bairros.json").read_text())
    px_km2 = abs(tr.a * tr.e) / 1e6

    # níveis: hoje, faixa 1-3 dias e referências históricas
    faixa = rel.get("faixa_nivel", {})
    horizontes = []
    for h in (0, 1, 2, 3):
        f = faixa.get(str(h)) if h else None
        lo = regua_atual + (f["p05"] if f else 0); hi = regua_atual + (f["p95"] if f else 0)
        horizontes.append(dict(horizonte_dias=h, nivel_central_m=round(regua_atual, 2),
                               nivel_min_m=round(max(lo, K0), 2), nivel_max_m=round(min(hi, K0 + KMAX * STEP), 2)))
    niveis = sorted({round(x, 2) for x in [regua_atual, 1.5, 2.0, 2.5, 2.88, 3.12, 3.5, 4.0]
                     + [h["nivel_min_m"] for h in horizontes] + [h["nivel_max_m"] for h in horizontes]})

    resumo, por_bairro, poligonos = [], [], []
    for modo, lim in [("dique funcionando", G["lim_resiste"]), ("sem dique", G["lim_falha"])]:
        flat = lim.ravel(); zf = z.ravel()
        for nivel in niveis:
            k = int(round((nivel - K0) / STEP)); cota = nivel + desloc
            m = lim <= k
            prof = np.where(m, cota - z, np.nan)
            pd_ = cota - zf[dom["pix"]]; at = flat[dom["pix"]] <= k
            resumo.append(dict(dique=modo, nivel_regua_m=nivel, cota_mdt_m=round(cota, 2), area_km2=round(m.sum() * px_km2, 2),
                               domicilios=int(at.sum()), domicilios_agua_acima_1m=int((at & (pd_ > 1)).sum()),
                               enderecos_total=int(at.sum())))
            if at.any():
                b = pd.DataFrame(dict(b=dom["bairro"][at], p=pd_[at])).groupby("b").agg(domicilios=("p", "size"), prof_media_m=("p", "mean")).reset_index()
                b["bairro"] = [bairros[i] for i in b.b]
                por_bairro.append(b.drop(columns="b").assign(dique=modo, nivel_regua_m=nivel))
            faixas = np.digitize(np.nan_to_num(prof, nan=-1), [0, .5, 1, 2]).astype("uint8"); faixas[~m] = 0
            nomes = {1: "ate 0,5 m", 2: "0,5 a 1 m", 3: "1 a 2 m", 4: "mais de 2 m"}
            for geom, v in shapes(faixas, mask=faixas > 0, transform=tr):
                poligonos.append(dict(dique=modo, nivel_regua_m=nivel, profundidade=nomes[int(v)], geometry=shape(geom)))
    res = pd.DataFrame(resumo)
    pb = pd.concat(por_bairro, ignore_index=True)
    pol = gpd.GeoDataFrame(poligonos, crs=crs)
    pol["geometry"] = pol.geometry.simplify(abs(tr.a))
    pol = pol.dissolve(by=["dique", "nivel_regua_m", "profundidade"], as_index=False).to_crs(4326)
    pol["geometry"] = pol.geometry.make_valid().set_precision(1e-9)
    for h in horizontes:
        for chave, nv in [("min", h["nivel_min_m"]), ("central", h["nivel_central_m"]), ("max", h["nivel_max_m"])]:
            for modo in ("dique funcionando", "sem dique"):
                linha = res[(res.dique == modo) & (np.isclose(res.nivel_regua_m, round(nv, 2)))]
                if len(linha):
                    h.setdefault("domicilios", {})[f"{chave}_{'resiste' if modo.startswith('dique') else 'falha'}"] = int(linha.domicilios.iloc[0])

    # suscetibilidade por bloco (correção aprendida) -> GeoJSON para o mapa
    S = joblib.load(ART / "suscetibilidade_blocos.joblib")
    bl = S["blocos"]; dm = bl.dominio.values
    p = np.full(len(bl), np.nan); p[dm] = S["modelo"].predict_proba(bl.loc[dm, S["features"]])[:, 1]
    if S.get("curva") is not None:            # versão 1.1: média com a curva do segundo limiar
        p[dm] = (p[dm] + S["curva"].predict(bl.loc[dm, S["coluna_curva"]])) / 2
    feats_geo = [dict(type="Feature", geometry=f["geometry"],
                      properties=dict(suscetibilidade=round(float(v), 3), imoveis=int(n)))
                 for f, v, n, d_ in zip(S["geojson"]["features"], p, bl.n_total, dm) if d_ and v >= 0.05]
    (SAIDA / "suscetibilidade_blocos.geojson").write_text(json.dumps(dict(type="FeatureCollection", features=feats_geo)))

    # tempo severo e saturação ------------------------------------------------------------
    if atualizar_previsao:
        try:
            pm.baixar_previsao(P["real"])
        except Exception as e:
            log(f"Previsão não atualizada ({e}); usando a última salva.")
    todos, horas, baixado = pm.ler_previsao(P["real"])
    pas = max(len(todos) - 7, 0)
    prev = todos.iloc[pas:]
    hist = pd.read_pickle(ART / "historico_chuva.pkl")
    contexto = pd.concat([hist.loc[hist.index < todos.index[0]], todos.iloc[:pas][["chuva_mm"]]])
    contexto["chuva_7d_mm"] = contexto.chuva_mm.rolling(7).sum()
    al = pm.alertas(prev, contexto, _carregar_redes(rel["tempo_severo_colunas"]), rel["tempo_severo_colunas"])

    sat = joblib.load(ART / "saturacao_chuva.joblib")
    from chuva_utils import carregar_chuva_api
    t = pd.Timestamp.today().normalize() - pd.Timedelta(days=1)
    try:
        ch = carregar_chuva_api((t - pd.Timedelta(days=70)).strftime("%Y-%m-%d"), t, cache=P["ml"] / "cache_chuva").set_index("data").loc[t]
        X = sat["blocos"].copy()
        for c_ in sat["cols_meteo"]:
            X[c_] = ch[c_]
        X["horizonte"] = 1
        ind = sat["modelo"].predict_proba(X[sat["features"]])[:, 1]
        ativo = regua_atual >= GATILHO_SATURACAO_M
        saturacao = dict(chuva_7d_mm=round(float(ch["precip_7d"]), 1), chuva_30d_mm=round(float(ch["precip_30d"]), 1),
                         chuva_60d_mm=round(float(ch["precip_60d"]), 1), blocos_indice_alto=int((ind >= .45).sum()),
                         alerta=bool(ativo and (ind >= .45).any()),
                         regra=f"vira alerta só com a régua a partir de {GATILHO_SATURACAO_M} m")
    except Exception as e:
        saturacao = dict(erro=str(e))

    # gravação no formato que o backend (scripts/importar_motor.py) já lê ------------------
    gerado = datetime.now(pm.TZ).isoformat(timespec="minutes")
    top = pb[(pb.dique == "dique funcionando") & np.isclose(pb.nivel_regua_m, round(regua_atual, 2))].sort_values("domicilios", ascending=False).head(12)
    cen = res[res.dique == "dique funcionando"].set_index("nivel_regua_m"); cen0 = res[res.dique == "sem dique"].set_index("nivel_regua_m")
    painel = dict(
        modelo="MARÉ modelo " + VERSAO, gerado_em=gerado, previsao_baixada_em=baixado,
        regua_atual=dict(valor_m=regua_atual, fonte=fonte_regua),
        horizontes=horizontes,
        alertas=json.loads(al.to_json(orient="records")),
        pior_nivel_por_dia=al.groupby("dia").nivel.agg(lambda s: max(s, key=lambda v: pm.NIVEIS.index(v) if v in pm.NIVEIS else -1)).to_dict(),
        enchente=dict(nivel_informado_m=round(regua_atual, 2), deslocamento_regua_mdt_m=desloc,
                      calibracao_2024=rel["enchente"]["calibracao_2024"],
                      cenario_atual=dict(dique_funcionando=cen.loc[round(regua_atual, 2)].to_dict(), sem_dique=cen0.loc[round(regua_atual, 2)].to_dict()),
                      referencia_2024=dict(regua_m=pm.REGUA_PICO_2024, domicilios_cadastrados=10680),
                      aviso_sem_dique=dict(rel["enchente"]["aviso_sem_dique"], nivel_informado_acima=bool(
                          regua_atual >= rel["enchente"]["aviso_sem_dique"]["acima_da_regua_m"])) if "aviso_sem_dique" in rel["enchente"] else None,
                      bairros_atual=top.round(2).to_dict(orient="records"),
                      cenarios=res.to_dict(orient="records"), mancha_geojson="cenarios_mancha.geojson",
                      fonte_domicilios=rel["domicilios"]["fonte"]),
        saturacao_chuva=saturacao,
        validacao=dict(suscetibilidade_blocos=rel["suscetibilidade_blocos"], tempo_severo=rel["tempo_severo"],
                       saturacao_chuva=rel["saturacao_chuva"], faixa_nivel=rel["faixa_nivel"],
                       comparacao_modelos=rel.get("comparacao_modelos")),
    )
    (SAIDA / "painel.json").write_text(json.dumps(painel, ensure_ascii=False, indent=1, default=str))
    res.to_csv(SAIDA / "cenarios_resumo.csv", index=False)
    pb.round(2).to_csv(SAIDA / "cenarios_por_bairro.csv", index=False)
    pol.to_file(SAIDA / "cenarios_mancha.geojson", driver="GeoJSON")
    al.to_csv(SAIDA / "alertas_7dias.csv", index=False)
    log(f"Previsão gravada em {SAIDA}")
    return painel
