"""
Previsão da progressão de alagamento nos próximos dias.

Uso:
    python prever_futuro.py 2024-05-22 --chuva INMET_....CSV
    python prever_futuro.py 2024-05-22 --chuva export.csv --horizontes 1 2 3 --saida-dir saidas/

O primeiro argumento é a DATA DE REFERÊNCIA (t): o último dia com chuva já observada.
O script gera um GeoJSON para cada horizonte (t+1, t+2, ...). O CSV de chuva precisa
ter o dia t e pelo menos 60 dias de histórico antes dele (o modelo usa acumulados de até 60 dias).

Use SEMPRE a mesma fonte de chuva do treino (INMET A887). Trocar de fonte muda a escala
das features e invalida a previsão.
"""
import argparse
import json
import os
import sys

import joblib
import pandas as pd

from chuva_utils import COLS_METEO, JANELAS, carregar_chuva_api, carregar_chuva_diaria

# Limiares sobre o ÍNDICE de risco. Não são probabilidades calibradas (o modelo usa
# class_weight="balanced"); trate como escala relativa e ajuste conforme a validação.
LIMIARES = [(0.75, "Alagamento Crítico"),
            (0.45, "Risco / Avanço da Lâmina"),
            (0.20, "Alerta de Saturação")]
ESTAGIO_NORMAL = "Normal / Seco"
ESTAGIO_FORA = "Fora do domínio (sem imóveis mapeados)"


def classificar(indice):
    for corte, nome in LIMIARES:
        if indice >= corte:
            return nome
    return ESTAGIO_NORMAL


def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("data_ref", nargs="?", default=None,
                    help="Último dia com chuva observada (AAAA-MM-DD). Padrão: ontem")
    ap.add_argument("--chuva", default="api",
                    help='"api" (Open-Meteo, padrão) ou CSV de chuva (INMET, Meteostat ou diário simples)')
    ap.add_argument("--modelo", default="modelo_enchente_pelotas.joblib")
    ap.add_argument("--horizontes", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--saida-dir", default=".")
    return ap.parse_args()


def main():
    args = parse_args()
    art = joblib.load(args.modelo)
    clf, features = art["modelo"], art["features"]
    df_blocos, geojson_base = art["df_blocos"], art["geojson_base"]

    if args.data_ref is None:
        args.data_ref = (pd.Timestamp.today().normalize() - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    t = pd.Timestamp(args.data_ref)
    if args.chuva == "api":
        if art.get("fonte_chuva") != "open-meteo":
            print("AVISO: o modelo foi treinado com chuva de CSV (INMET); retreine com --inmet api "
                  "para usar a API com a mesma escala.")
        inicio = (t - pd.Timedelta(days=max(JANELAS) + 5)).strftime("%Y-%m-%d")
        diario = carregar_chuva_api(inicio, t, cache="cache_chuva").set_index("data")
    else:
        diario = carregar_chuva_diaria(args.chuva).set_index("data")

    if t not in diario.index:
        sys.exit(f"Erro: {args.data_ref} fora do intervalo do CSV "
                 f"({diario.index.min().date()} a {diario.index.max().date()}).")
    linha = diario.loc[t]
    if linha[COLS_METEO].isna().any():
        sys.exit(f"Erro: faltam dados para as janelas de acumulado em {args.data_ref}. São necessários "
                 f"{max(JANELAS)} dias de histórico (o CSV começa em {diario.index.min().date()}).")
    if linha["horas_validas"] < 20:
        print(f"AVISO: o dia {args.data_ref} tem só {int(linha['horas_validas'])} h de dados; "
              f"a chuva do dia pode estar subestimada.")
    if max(args.horizontes) > max(art["horizontes_treino"]):
        print(f"AVISO: horizonte pedido maior que os usados no treino {art['horizontes_treino']}; "
              f"é extrapolação.")

    os.makedirs(args.saida_dir, exist_ok=True)
    dominio = df_blocos["dominio"].values
    print(f"[ref {args.data_ref}] chuva dia: {linha['precip_1d']:.1f} mm | "
          f"7d: {linha['precip_7d']:.1f} | 30d: {linha['precip_30d']:.1f} | 60d: {linha['precip_60d']:.1f} mm")

    for h in args.horizontes:
        X = df_blocos.copy()
        for c in COLS_METEO:
            X[c] = linha[c]
        X["horizonte"] = h
        indice = pd.Series(float("nan"), index=X.index)
        indice[dominio] = clf.predict_proba(X.loc[dominio, features])[:, 1]

        alvo = (t + pd.Timedelta(days=h)).strftime("%Y-%m-%d")
        saida = {"type": "FeatureCollection", "features": []}
        if "crs" in geojson_base:
            saida["crs"] = geojson_base["crs"]

        for i, feat in enumerate(geojson_base["features"]):
            v = indice.iloc[i]
            em_dominio = bool(dominio[i])
            saida["features"].append({
                "type": "Feature",
                "geometry": feat["geometry"],
                "properties": {
                    **feat["properties"],
                    "data_referencia": args.data_ref,
                    "data_alvo": alvo,
                    "horizonte_dias": h,
                    "chuva_1d_mm": round(float(linha["precip_1d"]), 1),
                    "chuva_7d_mm": round(float(linha["precip_7d"]), 1),
                    "chuva_30d_mm": round(float(linha["precip_30d"]), 1),
                    "indice_risco": round(float(v), 4) if em_dominio else None,
                    "estagio_progressao": classificar(v) if em_dominio else ESTAGIO_FORA,
                    "imoveis_expostos": int(df_blocos["n_total"].iloc[i]),
                },
            })

        caminho = os.path.join(args.saida_dir, f"previsao_enchente_{args.data_ref}_h{h}.geojson")
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(saida, f, ensure_ascii=False)

        em_risco = dominio & (indice.fillna(0).values >= LIMIARES[1][0])
        print(f"  t+{h} ({alvo}): {int(em_risco.sum())} blocos / "
              f"{int(df_blocos.loc[em_risco, 'n_total'].sum())} imóveis em risco ou alagamento -> {caminho}")


if __name__ == "__main__":
    main()