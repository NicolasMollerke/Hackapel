"""
Treino do modelo de progressão de enchentes - Pelotas/RS

Pergunta que o modelo responde:
    "Dado o que choveu até o dia t, o bloco de 128 m estará alagado no dia t+h?" (h = 1, 2, 3)

Uso:
    python treinar_modelo.py
    python treinar_modelo.py --inmet outro_arquivo.CSV --saida meu_modelo.joblib

ATENÇÃO - limite dos dados: existem só 2 datas com mancha mapeada (07/05 = mapa de RISCO,
25/05 = pico). O modelo, portanto, aprende "chuva acumulada alta -> blocos baixos alagam"
a partir de ~2 situações. Ele serve como protótipo; a validação por evento (abaixo)
mostra o quanto dá para confiar. Para prever progressão de verdade, adicione mais datas
rotuladas (EVENTOS) e, idealmente, o nível da Lagoa dos Patos / Canal São Gonçalo.
"""
import argparse
import json
import os
import sys

import joblib
import numpy as np
import pandas as pd
from pyproj import Transformer
from scipy.spatial import cKDTree
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

from chuva_utils import COLS_METEO, carregar_chuva_api, carregar_chuva_diaria

# ----------------------------------------------------------------------------------
# CONFIGURAÇÃO
# ----------------------------------------------------------------------------------
HORIZONTES = [1, 2, 3]  # dias à frente

# (data-alvo, tipo de rótulo). Para ampliar o treino, acrescente linhas aqui
# (e um tipo novo em rotulo_do_evento) quando tiver mais manchas/boletins datados.
EVENTOS = [
    ("2024-04-05", "seco"), ("2024-04-10", "seco"),
    ("2024-04-20", "seco"), ("2024-04-25", "seco"),
    ("2024-05-07", "risco_0705"),   # mapa de risco, não alagamento observado
    ("2024-05-25", "pico"),         # mancha do pico
]

TOPO = ["elev_media", "elev_min", "elev_max", "elev_desvio",
        "decl_media", "decl_p95", "elev_viz_min", "diff_cota_viz", "elev_viz_min_500"]

# Restrições de monotonicidade (-1 = quanto maior, menor o risco; +1 = quanto maior, maior o risco).
# Com tão poucas datas, sem isso o modelo pode aprender relações sem sentido físico
# (ex.: mais chuva acumulada -> menos risco).
MONOTONIA = {
    "elev_media": -1, "elev_min": -1, "elev_max": -1, "elev_viz_min": -1, "elev_viz_min_500": -1,
    "elev_desvio": 0, "decl_media": 0, "decl_p95": 0, "diff_cota_viz": 0,
    **{c: 1 for c in COLS_METEO},
    "horizonte": 0,
}


def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mdt", default="grade_mdt_128m.geojson")
    ap.add_argument("--inmet", default="api",
                    help='"api" baixa do Open-Meteo (padrão) ou caminho de um CSV do INMET/Meteostat')
    ap.add_argument("--cnefe-total", default="residenciais_totais_Pelotas_IBGE_2022(nmero_residencias).csv")
    ap.add_argument("--risco", default="residencias_areas_risco_v07052024(residencias_m).csv")
    ap.add_argument("--alagado", default="residencias_areas_alagadas(residencias_areas_alagadas).csv")
    ap.add_argument("--saida", default="modelo_enchente_pelotas.joblib")
    ap.add_argument("--permitir-sem-cnefe", action="store_true",
                    help="SÓ PARA TESTE: roda sem o CNEFE total. As métricas ficam sem validade.")
    return ap.parse_args()


# ----------------------------------------------------------------------------------
# 1) GRADE TOPOGRÁFICA
# ----------------------------------------------------------------------------------
def carregar_grade(caminho):
    with open(caminho, "r", encoding="utf-8") as f:
        geojson = json.load(f)
    cols = ["x", "y", "elev_media", "elev_min", "elev_max", "elev_desvio",
            "decl_media", "decl_p95", "fracao_valida", "conjunto"]
    df = pd.DataFrame([{c: ft["properties"][c] for c in cols} for ft in geojson["features"]])
    df.insert(0, "block_id", np.arange(len(df)))

    xy = df[["x", "y"]].values
    tree = cKDTree(xy)
    for raio, nome in [(185.0, "elev_viz_min"), (500.0, "elev_viz_min_500")]:
        viz = tree.query_ball_point(xy, r=raio)
        df[nome] = [df["elev_min"].values[v].min() for v in viz]
    df["diff_cota_viz"] = df["elev_media"] - df["elev_viz_min"]
    return geojson, df, tree


# ----------------------------------------------------------------------------------
# 2) IMÓVEIS (CNEFE) POR BLOCO
# ----------------------------------------------------------------------------------
def contar_por_bloco(caminho_csv, df_blocos, tree, transformer):
    df = pd.read_csv(caminho_csv, sep=";", usecols=["COD_UNICO_", "LATITUDE", "LONGITUDE"],
                     low_memory=False, encoding="utf-8-sig")
    df = df.drop_duplicates("COD_UNICO_")
    lat = pd.to_numeric(df["LATITUDE"].astype(str).str.replace(",", "."), errors="coerce")
    lon = pd.to_numeric(df["LONGITUDE"].astype(str).str.replace(",", "."), errors="coerce")
    ok = lat.notna() & lon.notna()
    px, py = transformer.transform(lon[ok].values, lat[ok].values)

    _, idx = tree.query(np.column_stack([px, py]), k=1)
    dentro = (np.abs(px - df_blocos["x"].values[idx]) <= 64.001) & \
             (np.abs(py - df_blocos["y"].values[idx]) <= 64.001)
    return pd.Series(idx[dentro]).value_counts()


def adicionar_imoveis(df_blocos, tree, args):
    tr = Transformer.from_crs("EPSG:4326", "EPSG:31982", always_xy=True)
    contagens = {
        "n_risco_0705": contar_por_bloco(args.risco, df_blocos, tree, tr),
        "n_alagado_pico": contar_por_bloco(args.alagado, df_blocos, tree, tr),
    }
    if os.path.exists(args.cnefe_total):
        contagens["n_total"] = contar_por_bloco(args.cnefe_total, df_blocos, tree, tr)
    elif args.permitir_sem_cnefe:
        print("  !! AVISO: CNEFE total ausente. Domínio = blocos já rotulados; métricas SEM validade.")
    else:
        sys.exit(f"Erro: '{args.cnefe_total}' não encontrado. Ele define quais blocos são urbanos "
                 f"(domínio do modelo). Informe --cnefe-total ou use --permitir-sem-cnefe só para teste.")
    for nome, s in contagens.items():
        df_blocos[nome] = s.reindex(df_blocos.index).fillna(0).astype(int)
    if "n_total" not in df_blocos:
        df_blocos["n_total"] = df_blocos[["n_risco_0705", "n_alagado_pico"]].max(axis=1)
    return df_blocos


# ----------------------------------------------------------------------------------
# 3) PAINEL DE TREINO: features em t  ->  rótulo em t+h
# ----------------------------------------------------------------------------------
def rotulo_do_evento(tipo, bl):
    if tipo == "seco":
        return np.zeros(len(bl), dtype=int)
    if tipo == "risco_0705":
        return (bl["n_risco_0705"].values > 0).astype(int)
    if tipo == "pico":
        return (bl["n_alagado_pico"].values > 0).astype(int)
    raise ValueError(tipo)


def montar_painel(blocos_urbanos, meteo):
    meteo_idx = meteo.set_index("data")
    paineis = []
    for data_alvo, tipo in EVENTOS:
        alvo = pd.Timestamp(data_alvo)
        y = rotulo_do_evento(tipo, blocos_urbanos)
        for h in HORIZONTES:
            t = alvo - pd.Timedelta(days=h)          # só informação disponível ATÉ t
            if t not in meteo_idx.index or meteo_idx.loc[t, COLS_METEO].isna().any():
                print(f"  !! sem histórico completo de chuva em {t.date()}; pulando {data_alvo} h={h}")
                continue
            tmp = blocos_urbanos.copy()
            for c in COLS_METEO:
                tmp[c] = meteo_idx.loc[t, c]
            tmp["horizonte"] = h
            tmp["data_alvo"] = alvo
            tmp["tipo"] = tipo
            tmp["alagado"] = y
            paineis.append(tmp)
    return pd.concat(paineis, ignore_index=True)


# ----------------------------------------------------------------------------------
# 4) MODELO E VALIDAÇÃO
# ----------------------------------------------------------------------------------
def novo_modelo(features):
    return HistGradientBoostingClassifier(
        max_depth=5, learning_rate=0.05, max_iter=200, min_samples_leaf=100,
        l2_regularization=1.0, class_weight="balanced", random_state=42,
        monotonic_cst=[MONOTONIA[f] for f in features],
    )


def metricas(y, p):
    if y.sum() == 0 or y.sum() == len(y):
        return float("nan"), float("nan")
    return roc_auc_score(y, p), average_precision_score(y, p)


def main():
    args = parse_args()

    print("1/5 - Grade topográfica (MDT 128 m)...")
    geojson, df_blocos, tree = carregar_grade(args.mdt)

    print("2/5 - Imóveis por bloco (CNEFE)...")
    df_blocos = adicionar_imoveis(df_blocos, tree, args)
    df_blocos["dominio"] = df_blocos["n_total"] > 0   # só prevemos onde há imóveis mapeados

    print("3/5 - Chuva (" + ("Open-Meteo API" if args.inmet == "api" else "CSV") + ", horário local, janelas completas)...")
    if args.inmet == "api":
        # 60 dias antes do primeiro evento, para as janelas de acumulado ficarem completas
        meteo = carregar_chuva_api("2023-12-01", "2024-12-31", cache="cache_chuva")
    else:
        meteo = carregar_chuva_diaria(args.inmet)
    artefato_fonte = "open-meteo" if args.inmet == "api" else "csv"
    incompletos = meteo[(meteo["horas_validas"] < 20)]
    print(f"  {len(meteo)} dias ({meteo['data'].min().date()} a {meteo['data'].max().date()}); "
          f"{len(incompletos)} dias com <20 h de dados.")

    print("4/5 - Painel de treino (features em t -> alvo em t+h)...")
    urbanos = df_blocos[df_blocos["dominio"]].copy()
    painel = montar_painel(urbanos, meteo)
    features = TOPO + COLS_METEO + ["horizonte"]
    print(f"  {len(painel):,} linhas | {painel['data_alvo'].nunique()} datas-alvo | "
          f"{painel['alagado'].mean():.1%} positivos")
    print("  >> Atenção: a chuva é igual para todos os blocos de uma data; o número de situações "
          "meteorológicas independentes é pequeno (datas x horizontes).")

    print("5/5 - Treino e validação...")
    relatorio = {}

    # (a) Validação espacial: treina em blocos 'treino', testa em 'val' e 'teste', só em datas alagadas
    m = novo_modelo(features).fit(painel.loc[painel["conjunto"] == "treino", features],
                                  painel.loc[painel["conjunto"] == "treino", "alagado"])
    for conj in ["val", "teste"]:
        sub = painel[(painel["conjunto"] == conj) & (painel["tipo"] != "seco")]
        auc, ap = metricas(sub["alagado"].values, m.predict_proba(sub[features])[:, 1])
        relatorio[f"espacial_{conj}"] = {"auc": auc, "ap": ap}
        print(f"  [espacial/{conj}] AUC={auc:.3f}  AP={ap:.3f}   (só datas alagadas, {int(sub['alagado'].sum())} positivos)")

    # (b) Validação por evento: deixa uma data-alvo inteira de fora (generalização temporal)
    for data_alvo, tipo in EVENTOS:
        if tipo == "seco":
            continue
        alvo = pd.Timestamp(data_alvo)
        tr = painel[painel["data_alvo"] != alvo]
        te = painel[painel["data_alvo"] == alvo]
        mm = novo_modelo(features).fit(tr[features], tr["alagado"])
        p = mm.predict_proba(te[features])[:, 1]
        auc, ap = metricas(te["alagado"].values, p)
        media_pos = p[te["alagado"].values == 1].mean()
        relatorio[f"evento_{data_alvo}"] = {"auc": auc, "ap": ap, "score_medio_positivos": media_pos}
        print(f"  [evento fora {data_alvo}] AUC={auc:.3f}  AP={ap:.3f}  score médio nos blocos alagados={media_pos:.2f}")

    # (c) Checagem de sanidade: o score deve crescer com a chuva (mesmos blocos, cenário sintético)
    final = novo_modelo(features).fit(painel[features], painel["alagado"])
    baixo = urbanos[urbanos["elev_media"] <= urbanos["elev_media"].quantile(0.10)].copy()
    ref = meteo.dropna(subset=COLS_METEO).set_index("data")
    for nome, dt in [("seco 2024-04-04", "2024-04-04"), ("pré-pico 2024-05-22", "2024-05-22"), ("2024-05-24", "2024-05-24")]:
        base = baixo.copy()
        for c in COLS_METEO:
            base[c] = ref.loc[pd.Timestamp(dt), c]
        base["horizonte"] = 1
        print(f"  [sanidade] blocos mais baixos, chuva de {nome}: score médio={final.predict_proba(base[features])[:, 1].mean():.2f}")

    artefato = {
        "modelo": final,
        "features": features,
        "cols_meteo": COLS_METEO,
        "horizontes_treino": HORIZONTES,
        "df_blocos": df_blocos,
        "geojson_base": geojson,
        "relatorio_validacao": relatorio,
        "fonte_chuva": artefato_fonte,
    }
    joblib.dump(artefato, args.saida, compress=3)
    print(f"Modelo salvo em '{args.saida}'.")


if __name__ == "__main__":
    sys.exit(main())