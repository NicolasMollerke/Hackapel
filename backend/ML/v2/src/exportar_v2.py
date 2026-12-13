"""Rodada completa do v2 para o banco: 9 horizontes e 7 cenários, com manchas, microrregiões e infraestrutura.

Lê só resultados/previsao_enchentes.json e risco_por_bairro.csv (nada de rede) e grava em resultados/app/:
  previsoes_v2.json .... níveis em milímetros, P05/P50/P95, valor esperado, confiabilidade e a chave de cada mancha
  manchas_v2.json ...... {chave: {parametros, mancha}}; uma por combinação de parâmetros, sem repetição
A mancha de cada previsão é CONDICIONAL ao nível mediano (P50); os domicílios são a distribuição da rodada.
Uso: python src/exportar_v2.py (o exportar_app.py chama no fim).
"""
import json
from datetime import datetime, timedelta, timezone

import pandas as pd

import manchas
from pacote import V2, Pacote

RES, APP, FUSO = V2 / "resultados", V2 / "resultados/app", timezone(timedelta(hours=-3))


def com_fuso(texto):
    t = datetime.fromisoformat(texto)
    return t if t.tzinfo else t.replace(tzinfo=FUSO)


def montar(doc, risco, P):
    regua, bombas = doc["leitura"]["regua"], doc["estado_protecao"]["bombas_fracao_disponivel"]
    medida, emitida, mapa = com_fuso(doc["leitura"]["hora"]), com_fuso(doc["gerado_em"]), P.mapa()
    detalhe = json.loads((V2 / "config/horizontes.json").read_text())["detalhe"]
    por_chave, horizontes = {}, []
    for d in doc["horizontes"]:
        h, nivel, chuva = d["h"], d["nivel"], d["chuva_prevista_24h_mm"]
        cenarios = {}
        for k, c in d["cenarios"].items():
            o = dict(nome=c["nome"], domicilios=c["domicilios"], esperado=c.get("esperado"), nota=c.get("nota"))
            if k != "G":  # G é só a faixa entre A e D: sem mediana, sem mapa
                p = manchas.parametros(nivel["p50"], regua, k, chuva, bombas)
                ch = manchas.chave(p)
                if ch not in por_chave:
                    por_chave[ch] = manchas.calcular(P, nivel["p50"], regua, k, chuva, bombas, _mapa=mapa)
                r = risco[(risco.horizonte_h == h) & (risco.cenario == k) & (risco.domicilios_esperados >= .5)]
                o |= dict(chave_mancha=ch, infraestrutura=por_chave[ch]["infraestrutura"],
                          infraestrutura_por_tipo=c.get("infraestrutura_prob_50", {}),
                          microrregioes=[dict(codigo=x.codigo, nome=x.microrregiao, macrorregiao=x.macrorregiao,
                                              domicilios=float(x.domicilios_esperados), prob_media=float(x.prob_media))
                                         for x in r.sort_values("domicilios_esperados", ascending=False).itertuples()])
            cenarios[k] = o
        horizontes.append(dict(
            horizonte_h=h, alvo=(medida + timedelta(hours=h)).isoformat(), nivel=nivel,
            prob_acima_atencao=d["prob_acima_atencao"], chuva_24h_mm=chuva, confiabilidade=d["situacao"],
            cobertura_em_cheia=detalhe.get(str(h), {}).get("cobertura_minima_em_cheia"), cenarios=cenarios))
    v2 = dict(versao=doc["versao"], rotulo=doc["rotulo"], gerado_em=emitida.isoformat(), terreno=manchas.versao_terreno(),
              modelo_nivel=doc["modelo_nivel"], cota_atencao_m=doc["cota_atencao_m"],
              leitura=doc["leitura"] | dict(hora=medida.isoformat()), estado_protecao=doc["estado_protecao"],
              avisos=doc["avisos"], limites=doc["limites"],
              do_v1=["tempo severo", "suscetibilidade por bloco", "saturação do solo", "domicílios por bairro"])
    return v2 | dict(horizontes=horizontes), {
        ch: dict(parametros=o["parametros"], mancha=o["mancha"]) for ch, o in por_chave.items()}


def main():
    doc = json.loads((RES / "previsao_enchentes.json").read_text())
    v2, por_chave = montar(doc, pd.read_csv(RES / "risco_por_bairro.csv"), Pacote())
    grava = lambda nome, o: (APP / nome).write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")))
    grava("previsoes_v2.json", v2)
    grava("manchas_v2.json", por_chave)
    # O painel.json leva o mesmo horário: o importador recusa arquivos de rodadas diferentes.
    f = APP / "painel.json"
    painel = json.loads(f.read_text())
    painel["v2"] = {k: v for k, v in v2.items() if k != "horizontes"}
    painel["regua_atual"] |= dict(valor_m=v2["leitura"]["nivel_m"], medido_em=v2["leitura"]["hora"],
                                  referencia=v2["leitura"]["regua"])
    f.write_text(json.dumps(painel, ensure_ascii=False, indent=1))
    print("v2:", len(v2["horizontes"]), "horizontes,", len(por_chave), "manchas")


if __name__ == "__main__":
    main()
