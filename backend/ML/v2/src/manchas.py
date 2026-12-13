"""Impacto condicional a UM nível fixo: mancha por profundidade, domicílios, microrregiões e infraestrutura.

Usado na exportação da rodada (exportar_v2.py) e nas simulações do painel (impacto_painel.py), com as contas
de nucleo.py. Não confundir com prever.rodar, que dá a DISTRIBUIÇÃO da rodada (P05, P50, P95).
A chave identifica a geometria: muda se mudar régua, terreno, calibração, cenário, nível (mm), chuva ou bombas.
"""
import hashlib
import json
from functools import lru_cache

import numpy as np

from nucleo import CENARIOS, curva, entrada, interno_chuva, prob
from pacote import DESLOC, MODELOS

ALGORITMO = "manchas-1"  # mude ao alterar a forma de gerar a geometria
CLASSES = [(1e-6, "ate 0,5 m"), (.5, "0,5 a 1 m"), (1, "1 a 2 m"), (2, "mais de 2 m")]
MIN_PIXELS, SIMPLIFICA_M = 12, 10


@lru_cache(1)
def versao_terreno():
    h = hashlib.sha256()
    for nome in ("terreno_v2.npz", "calibracao_mancha.json"):
        h.update((MODELOS / nome).read_bytes())
    return h.hexdigest()[:12]


def chuva_do_cenario(cenario, chuva_mm, bombas):
    """Chuva e bombeamento que valem no cenário, com a regra de prever.rodar: em E e F as bombas param;
    nos demais, a chuva só entra quando alguém informou a capacidade das bombas."""
    chuva_mm = float(chuva_mm or 0)
    if chuva_mm <= 0 or (cenario not in "EF" and bombas is None):
        return 0., 1.
    return chuva_mm, 0. if cenario in "EF" else float(bombas)


def parametros(nivel, regua, cenario, chuva_mm=0, bombas=None):
    if cenario not in "ABCDEF" or len(cenario) != 1:
        raise ValueError("G é uma faixa entre A e D, sem mapa próprio" if cenario == "G" else f"Cenário inválido: {cenario}")
    if regua not in DESLOC:
        raise ValueError(f"Régua inválida: {regua}")
    if not -1 < nivel < 5:
        raise ValueError("Nível fora da faixa física (-1 a 5 m)")
    if bombas is not None and not 0 <= bombas <= 1:
        raise ValueError("A fração das bombas deve ficar entre 0 e 1")
    c, b = chuva_do_cenario(cenario, chuva_mm, bombas)
    return dict(motor="MARÉ v2", algoritmo=ALGORITMO, terreno=versao_terreno(), regua=regua, cenario=cenario,
                nivel_mm=int(round(nivel * 1000)), chuva_mm=round(c, 1), bombas=round(b, 3))


def chave(p):
    return hashlib.sha256(json.dumps(p, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def profundidade(pk, cal, agua, cen, chuva_mm, bombas, frac=.5):
    """Profundidade onde a chance de alagar é de 50% ou mais: a maior entre a água do canal e a da chuva."""
    k = pk["comp"] > 0
    h = np.full(len(pk["comp"]), agua)
    if cen == "B":
        b = pk["fundo"][pk["comp"]]
        h = np.where(k, np.minimum(b + frac * np.maximum(agua - b, 0), agua), agua)
    canal = curva(agua - entrada(pk, cen, agua, frac), cal) >= .5
    f = np.where(canal, h - pk["cota"], 0)
    if chuva_mm > 0:
        f = np.maximum(f, np.where(k, interno_chuva(pk, chuva_mm, bombas)[pk["comp"]] - pk["cota"], 0))
    return np.where(prob(pk, cal, agua, cen, chuva_mm, bombas) >= .5, np.maximum(f, .01), 0)


def poligonos(P, pk, prof):
    """Um MultiPolygon GeoJSON (graus) por classe de profundidade."""
    from rasterio.features import shapes, sieve
    from rasterio.warp import transform_geom
    from shapely import make_valid, set_precision, union_all
    from shapely.geometry import mapping, shape
    z = np.zeros(P.shape, "uint8")
    z.ravel()[P.pix] = np.digitize(prof, [c for c, _ in CLASSES])
    z = sieve(z, MIN_PIXELS)
    saida = []
    for c, (_, nome) in enumerate(CLASSES, 1):
        partes = [shape(g) for g, _ in shapes(z, mask=z == c, transform=P.tr)]
        if not partes:
            continue
        u = union_all(partes)
        g = shape(transform_geom(P.crs, "EPSG:4326", mapping(u.simplify(SIMPLIFICA_M))))
        g = make_valid(set_precision(g, 1e-5))
        saida.append(dict(profundidade=nome, area_km2=round(u.area / 1e6, 3), geometry=mapping(g)))
    return saida


def calcular(P, nivel, regua, cenario, chuva_mm=0, bombas=None, com_mancha=True, _mapa=None):
    p = parametros(nivel, regua, cenario, chuva_mm, bombas)
    agua, c, b = p["nivel_mm"] / 1000 + float(np.mean(DESLOC[regua])), p["chuva_mm"], p["bombas"]
    ca = P.casas()
    casas = P.casa_n * prob(ca, P.cal, agua, cenario, c, b)
    prof = profundidade(ca, P.cal, agua, cenario, c, b)
    micro = []
    for i, m in enumerate(P.mr):
        s = P.casa_mr == i
        n = float(casas[s].sum())
        if n >= .5:
            micro.append(dict(codigo=m["codigo"], nome=m["nome"], macrorregiao=m["macro"], domicilios=round(n, 1),
                              prob_media=round(n / max(P.casa_n[s].sum(), 1), 4),
                              prof_media_m=round(float((casas[s] * prof[s]).sum() / n), 2)))
    inf, ik = P.infra()
    pi = prob(ik, P.cal, agua, cenario, c, b)
    infra = [dict(nome=r.nome, tipo=r.tipo, lon=round(r.lon, 5), lat=round(r.lat, 5), prob=round(float(q), 3))
             for r, q in zip(inf.itertuples(), pi) if q >= .5]
    o = dict(chave=chave(p), parametros=p, nome_cenario=CENARIOS[cenario], tipo="condicional",
             domicilios=int(round(casas.sum())), microrregioes=sorted(micro, key=lambda m: -m["domicilios"]),
             infraestrutura=infra)
    if com_mancha:
        pk = _mapa if _mapa is not None else P.mapa()
        o["mancha"] = poligonos(P, pk, profundidade(pk, P.cal, agua, cenario, c, b))
    return o
