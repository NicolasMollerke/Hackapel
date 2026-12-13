"""Módulo D, integração probabilística. Só numpy: é o que roda na previsão e o que o mapa HTML repete em JavaScript.

Cenários (condicionais; NENHUM recebe probabilidade de ocorrência):
 A contida .......... a água não entra nos compartimentos atrás de aterros/diques (comportamento observado em 2024)
 B parcial .......... a água interna chega a uma fração hipotética do desnível (25%, 50%, 75%)
 C excedida ......... a água passa pelas passagens do terreno de 2015 e enche sem limite de volume (conservador)
 D falha informada .. só quando a Defesa Civil informa: água interna = água externa
 E bombas ........... chuva acumula nos compartimentos com bombeamento reduzido
 F composto ......... D (ou B) + E juntos
 G desconhecido ..... mostra a faixa de A a D, sem escolher
"""
import numpy as np
CENARIOS = dict(A="Proteção operando", B="Capacidade parcialmente reduzida", C="Capacidade de contenção excedida", D="Falha informada pela Defesa Civil",
                E="Casas de bombas indisponíveis", F="Comprometimento + chuva intensa + nível alto", G="Estado desconhecido (faixa de A a D)")


def curva(m, cal):
    """Probabilidade de alagar dada a margem m = água (MDT) - nível de entrada. Calibrada com os 19.668 domicílios fora de compartimento em 2024."""
    return cal["piso"] * 0 + 1 / (1 + np.exp(-np.clip((m - cal["desvio"]) / cal["tau"], -40, 40)))


def entrada(pk, cen, agua, frac=.5):
    """Nível de entrada por pixel/casa no cenário. Em B, devolve a entrada equivalente para a água externa dada."""
    k = pk["comp"] > 0
    if cen in "AE": return np.where(k, 9., pk["contida"])
    if cen == "C": return pk["aberta"]
    d = np.where(k, pk["cota"], pk["aberta"])
    if cen in "DF": return d
    if cen == "B":
        base = pk["fundo"][pk["comp"]]; h = np.minimum(base + frac * np.maximum(agua - base, 0), agua); return np.where(k, pk["cota"] + (agua - h), pk["contida"])
    raise ValueError(cen)


def interno_chuva(pk, chuva_mm, cap):
    """Cota da água da chuva em cada compartimento: volume escoado (Rv = 0,05 + 0,9 x impermeável, Schueler 1987) menos bombeamento em 24 h."""
    V = pk["bacia_m2"] * chuva_mm / 1e3 * (0.05 + 0.9 * pk["imperm"]); Q = pk["bomba_m3s"] * cap * 86400; V = np.maximum(V - Q, 0); V[0] = 0
    return np.array([np.interp(v, pk["vol"][i], pk["niv"]) if v > 1 else -9. for i, v in enumerate(V)])


def prob_chuva(pk, chuva_mm, cap, tau=.10):
    h = interno_chuva(pk, chuva_mm, cap)[pk["comp"]]; return np.where((pk["comp"] > 0) & (h > -5), 1 / (1 + np.exp(-np.clip((h - pk["cota"]) / tau, -40, 40))), 0.)


def prob(pk, cal, agua, cen, chuva_mm=0., cap=1., frac=.5):
    """Probabilidade condicional ao cenário, para água externa 'agua' (m, MDT)."""
    p = curva(agua - entrada(pk, cen, agua, frac), cal)
    if chuva_mm > 0: p = 1 - (1 - p) * (1 - prob_chuva(pk, chuva_mm, 0. if cen == "E" and cap == 1 else cap))
    return p


def agua_enchimento(pk, agua, horas, enc):
    """Água no pôlder central após 'horas' com o canal parado em 'agua', entrando só pela passagem (modulo_c_balanco), sem bombas."""
    v = np.interp(agua, enc["agua"], enc["q"]) * horas * 3600; return min(float(np.interp(v, pk["vol"][enc["compartimento"]], pk["niv"])), agua) if v > 1 else -9.


def prob_enchimento(pk, cal, agua, horas, enc):
    """Cenário D com volume limitado no pôlder central. Os outros compartimentos não têm taxa calculada e seguem como em D."""
    h = np.where(pk["comp"] == enc["compartimento"], agua_enchimento(pk, agua, horas, enc), agua); return curva(h - entrada(pk, "D", agua), cal)


def amostras_nivel(nivel, resid, centro, n, rng):
    """Nível futuro = nível atual + mudança prevista + erro sorteado dos resíduos fora da amostra."""
    return nivel + centro + np.interp(rng.random(n), np.linspace(.005, .995, len(resid)), resid)


def monte_carlo(pk, peso, cal, niveis, cen, rng, desl=(-.26, -.08), chuva=None, cap=1., grade=None):
    """Propaga incerteza do nível, da referência vertical e, em B, da fração interna. Devolve (amostras de domicílios, P média por casa).
    Como P só depende da água T, tabela-se g(T) numa grade de 2 cm e interpola: milhares de sorteios custam pouco."""
    T = niveis + rng.uniform(*desl, len(niveis)); g = np.arange(-1, 5.01, .02) if grade is None else grade; f = rng.uniform(.25, .75, len(niveis)) if cen == "B" else None; pc = prob_chuva(pk, *(chuva or (0, 1))) if chuva else 0.
    if cen != "B":
        tab = np.array([(peso * (1 - (1 - curva(t - entrada(pk, cen, t), cal)) * (1 - pc))).sum() for t in g]); w = np.histogram(np.clip(T, g[0], g[-1]), np.r_[g - .01, g[-1] + .01])[0] / len(T)
        P = sum(wi * (1 - (1 - curva(t - entrada(pk, cen, t), cal)) * (1 - pc)) for wi, t in zip(w, g) if wi > 0); return np.interp(T, g, tab), P
    fs = (.25, .5, .75); tabs = np.array([[(peso * prob(pk, cal, t, "B", frac=q)).sum() for t in g] for q in fs]); ix = np.searchsorted([.375, .625], f); S = np.array([np.interp(T, g, tabs[k]) for k in range(3)])[ix, np.arange(len(T))]
    P = np.mean([prob(pk, cal, t, "B", frac=q) for t in np.quantile(T, np.linspace(.02, .98, 25)) for q in fs], 0); return S, P


def combinar(pc, pesos, fonte):
    """Lei da probabilidade total. Só aceita pesos informados por alguém identificado; sem fonte, recusa."""
    if not fonte or abs(sum(pesos.values()) - 1) > 1e-6 or any(v < 0 for v in pesos.values()): raise ValueError("Pesos precisam somar 1 e ter fonte técnica identificada; sem isso, mantenha os cenários separados.")
    return sum(w * pc[k] for k, w in pesos.items())
