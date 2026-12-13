"""O que falta neste computador para treinar, em palavras. Só a biblioteca padrão: a central pergunta antes de começar.

Uso: python src/dados_treino.py   # escreve o que falta, ou nada
"""
from importlib.util import find_spec
from pathlib import Path

V2 = Path(__file__).resolve().parents[1]


def falta_de_dados(v2=V2):
    bruto = v2 / "dados_brutos"
    if not list((bruto / "meteo").glob("era5_pelotas_*.csv.gz")):
        return "Faltam as séries históricas do tempo (ERA5) neste computador. Elas não ficam no repositório: rode src/baixar_meteo.py."
    for ano, regua, cod in (("2024", "Porto", "88810100"), ("2026", "Eclusa", "88690050")):
        if not list((bruto / "ana/telemetria").glob(f"{cod}_{ano}-*.xml")):
            return f"Faltam as medições da régua {regua} em {ano}, usadas para conferir a cheia. Rode src/baixar_ana.py."
        if not list((bruto / "gfs").glob(f"prev_*_{ano}.csv.gz")):
            return f"Faltam as previsões do tempo arquivadas de {ano}. Rode src/baixar_meteo.py."
    if not (v2 / "experimentos/a_melhor_rede.json").exists():
        return "Falta a configuração da rede escolhida nos experimentos (a_melhor_rede.json)."
    return None


def faltam_pacotes(nomes=("torch", "sklearn", "joblib", "pandas")):
    f = [n for n in nomes if find_spec(n) is None]
    return f"Faltam pacotes do modelo: {', '.join(f)}. Instale com ML/v2/requirements.txt." if f else None


if __name__ == "__main__":
    print(falta_de_dados() or faltam_pacotes() or "", end="")
