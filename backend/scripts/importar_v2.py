"""Parte do importador que cuida da rodada completa do v2 (previsoes_v2.json e manchas_v2.json).

Uma previsão por horizonte (0, 1, 3, 6, 12, 24, 48, 72 e 168 h) e cenário (A a G). G é só a faixa entre
A e D: entra sem mediana, sem média e sem mancha, e não pode ser aprovada.
"""

from datetime import datetime
from decimal import Decimal

DIQUE = {"A": "resiste", "D": "falha"}


def _d(valor, casas: int):
    return None if valor is None else Decimal(str(round(float(valor), casas)))


PRAZOS_H = (0, 1, 3, 6, 12, 24, 48, 72, 168)
CENARIOS = tuple("ABCDEFG")


def conferir_completa(plano: dict) -> None:
    """Uma rodada nova do v2 tem os 9 prazos x 7 cenários e diz de qual régua é. Sem isso ela entraria pela
    metade (só A e D, sem régua) e ninguém conseguiria ajustar as previsões."""
    from scripts.importar_motor import ErroImportacao

    tem = {(p["horizonte_horas"], p["cenario"]) for p in plano["previsoes"]}
    faltam = {(h, c) for h in PRAZOS_H for c in CENARIOS} - tem
    sem_regua = [p for p in plano["previsoes"] if not p.get("referencia")]
    if faltam or sem_regua or not plano["execucao"].get("referencia"):
        raise ErroImportacao(
            f"rodada incompleta do MARÉ v2: faltam {len(faltam)} das {len(PRAZOS_H) * len(CENARIOS)} previsões"
            f"{' e a régua da leitura' if sem_regua or not plano['execucao'].get('referencia') else ''}. "
            "A saída é do formato antigo: rode o modelo de novo com o código atual."
        )


def completar(plano: dict, v2: dict, manchas: dict, entradas_base: dict) -> None:
    """Troca as previsões do formato antigo pelas da rodada completa. Altera `plano`."""
    from scripts.importar_motor import ErroImportacao, resumo_da_execucao

    marca = (plano["execucao"]["painel"].get("v2") or {}).get("gerado_em")
    if marca != v2["gerado_em"]:
        raise ErroImportacao(
            f"painel.json ({marca}) e previsoes_v2.json ({v2['gerado_em']}) são de rodadas diferentes. "
            "Rode exportar_app.py de novo."
        )
    leitura, emitida = v2["leitura"], datetime.fromisoformat(v2["gerado_em"])
    # Domicílios por bairro ainda vêm do formato antigo (A e D, em dias inteiros).
    bairros = {(p["horizonte_horas"], p["cenario"]): p["impactos"] for p in plano["previsoes"]}

    previsoes = []
    for h in v2["horizontes"]:
        horas, nivel = h["horizonte_h"], h["nivel"]
        for cenario, c in h["cenarios"].items():
            dom = c["domicilios"]
            previsoes.append({
                "horizonte_horas": horas,
                # Só dias inteiros: 1, 3, 6 e 12 h não viram "hoje".
                "horizonte_dias": horas // 24 if horas % 24 == 0 else None,
                "cenario": cenario,
                "cenario_dique": DIQUE.get(cenario),
                "nivel_canal_m": _d(nivel["p50"], 3),
                "nivel_min_m": _d(nivel["p05"], 3),
                "nivel_max_m": _d(nivel["p95"], 3),
                "nivel_mancha_m": _d(nivel["p50"], 3),
                "domicilios_atingidos": dom["p50"],
                "domicilios_p05": dom["p05"],
                "domicilios_p95": dom["p95"],
                "domicilios_esperado": _d(c["esperado"], 1),
                "prob_atencao": _d(h["prob_acima_atencao"], 4),
                "chuva_24h_mm": _d(h["chuva_24h_mm"], 1),
                "confiabilidade": h["confiabilidade"],
                "referencia": leitura["regua"],
                "emitida_em": emitida,
                "alvo_em": datetime.fromisoformat(h["alvo"]),
                "chave_mancha": c.get("chave_mancha"),
                "detalhes": {
                    "nome_cenario": c["nome"],
                    "nota": c.get("nota"),
                    "cobertura_em_cheia": h["cobertura_em_cheia"],
                    "microrregioes": c.get("microrregioes", []),
                    "infraestrutura": c.get("infraestrutura", []),
                },
                "entradas": {
                    **entradas_base,
                    "regua_m": leitura["nivel_m"],
                    "regua_medida_em": leitura["hora"],
                    "cenario_modelo": c["nome"],
                    "bombas": (v2.get("estado_protecao") or {}).get("bombas_fracao_disponivel"),
                    "nivel_mancha_m": nivel["p50"],
                    "domicilios_faixa": {"min": dom["p05"], "max": dom["p95"]},
                },
                "impactos": bairros.get((horas, cenario), []),
            })
    faltam = {p["chave_mancha"] for p in previsoes if p["chave_mancha"]} - set(manchas)
    if faltam:
        raise ErroImportacao(f"manchas_v2.json não tem {len(faltam)} manchas citadas em previsoes_v2.json.")

    plano["previsoes"] = previsoes
    plano["manchas"] = {}
    plano["manchas_v2"] = {
        chave: {**m, "cenario_dique": DIQUE.get(m["parametros"]["cenario"])} for chave, m in manchas.items()
    }
    plano["execucao"].update(
        regua_m=_d(leitura["nivel_m"], 3), referencia=leitura["regua"],
        regua_medida_em=datetime.fromisoformat(leitura["hora"]),
        qualidade_regua="bruta" if leitura["fonte"].startswith("ANA") else "informada",
        resumo={
            # As previsões do resumo já têm o que o aprendizado precisa depois da limpeza de 30 dias.
            **resumo_da_execucao([p for p in previsoes if p["cenario"] in DIQUE], plano["alertas"]),
            "nivel_previsto": [
                {"horizonte_horas": h["horizonte_h"], "alvo": h["alvo"], **h["nivel"]} for h in v2["horizontes"]
            ],
            "leitura": leitura,
            "emitida_em": v2["gerado_em"],
        },
    )
