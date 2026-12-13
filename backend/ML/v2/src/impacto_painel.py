"""Impacto condicional para níveis fixos, pedido pela API (simulações e ajustes). Roda no ambiente do ML, sem rede.

Entrada (stdin): {"pedidos": [{"nivel", "regua", "cenario", "chuva_mm", "bombas"}, ...]}. Saída (stdout): lista na
mesma ordem, com os campos de manchas.calcular. Um pedido inválido devolve {"erro": ...} no lugar do resultado.
"""
import json
import sys

from manchas import calcular
from pacote import Pacote


def main():
    pedidos = json.load(sys.stdin)["pedidos"]
    P = Pacote()
    mapa = P.mapa()
    saida = []
    for p in pedidos:
        try:
            saida.append(calcular(P, **p, _mapa=mapa))
        except ValueError as erro:
            saida.append(dict(erro=str(erro)))
    json.dump(saida, sys.stdout, allow_nan=False, ensure_ascii=False)


if __name__ == "__main__":
    main()
