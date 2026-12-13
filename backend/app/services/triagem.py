"""Triagem assistida por regras: sugere prioridade e tipo, com os motivos. Quem decide é uma pessoa.

As regras só AUMENTAM a urgência. Nada é descartado, unido ou encerrado aqui, nunca.
"""

import math
import re
import unicodedata

TIPOS = ("socorro", "ilhadas", "alagamento", "bloqueio", "abrigo", "ajuda", "doacao", "relato")
URGENTES = ("socorro", "ilhadas")  # pedidos de SOS
PRIORIDADES = ("critica", "alta", "media", "baixa")
_BASE = {"socorro": "critica", "ilhadas": "critica", "abrigo": "alta", "ajuda": "media", "alagamento": "media",
         "bloqueio": "media", "doacao": "baixa", "relato": "baixa"}

_SINAIS = [  # (expressão sem acento, prioridade mínima, motivo)
    (r"ilhad|telhado|pres[oa]s? (em|no|na|dentro)|nao consig\w+ sair|sem saida|arrastad|afog", "critica", "fala em pessoa presa, ilhada ou levada pela água"),
    (r"socorro|resgat|desmai|nao respira|infart|sangr|inconscient", "critica", "fala em socorro ou emergência de saúde"),
    (r"choque|fio (caid|solt|no chao)|eletrocut|poste cai", "critica", "fala em risco elétrico"),
    (r"cadeirante|acamad|deficien|gestante|gravida|bebe|recem.nascid", "alta", "cita pessoa com mobilidade reduzida, gestante ou bebê"),
    (r"idos[oa]|crianca|insulina|oxigenio|hemodialise|remedio", "alta", "cita idoso, criança ou remédio de uso contínuo"),
    (r"agua (subindo|entrando|na cintura|no peito)|entrou agua|subindo rapido", "alta", "a água está subindo ou entrou na casa"),
]


def _limpo(t: str | None) -> str:
    return unicodedata.normalize("NFD", (t or "").lower()).encode("ascii", "ignore").decode()


def distancia_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    """(lat, lon) em graus -> metros (haversine)."""
    la, lo, lb, lp = map(math.radians, (*a, *b))
    h = math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin((lp - lo) / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def sugerir(tipo: str, descricao: str | None, pessoas: int | None) -> dict:
    prioridade, motivos = _BASE[tipo], [f"tipo informado: {tipo}"]
    texto, sugerido = _limpo(descricao), tipo
    for expressao, minimo, motivo in _SINAIS:
        if re.search(expressao, texto):
            motivos.append(motivo)
            if PRIORIDADES.index(minimo) < PRIORIDADES.index(prioridade):
                prioridade = minimo
            if minimo == "critica" and tipo not in URGENTES:
                sugerido = "socorro"
    if pessoas and pessoas >= 5 and prioridade != "critica":
        motivos.append(f"{pessoas} pessoas")
        prioridade = PRIORIDADES[max(PRIORIDADES.index(prioridade) - 1, 1)]
    return {"prioridade": prioridade, "tipo_sugerido": sugerido, "motivos": motivos, "metodo": "regras v1"}
