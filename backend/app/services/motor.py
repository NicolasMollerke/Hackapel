"""Cálculos do MARÉ v2 sob demanda (simulações e ajustes), em outro processo e com cache no banco.

A API não importa o modelo: chama ML/v2/src/impacto_painel.py no Python do v2. O resultado é sempre o impacto
CONDICIONAL a um nível fixo, não a distribuição da rodada.
"""

import hashlib
import json
import os
import subprocess
import sys
import threading
from functools import lru_cache
from pathlib import Path

from sqlalchemy.orm import Session

from app.config.manchas import PROFUNDIDADE_PARA_ACAO
from app.models.publicacao import CalculoMotor

PASTA_V2 = Path(__file__).resolve().parents[2] / "ML" / "v2"
LIMITE_S = 90
_trava = threading.Lock()  # um cálculo por vez: cada um usa bastante memória


class MotorIndisponivel(Exception):
    pass


class PedidoInvalido(ValueError):
    pass


def python_v2() -> str:
    if os.environ.get("MARE_V2_PYTHON"):
        return os.environ["MARE_V2_PYTHON"]
    for nome in ("bin/python", "Scripts/python.exe"):
        if (PASTA_V2 / ".venv" / nome).exists():
            return str(PASTA_V2 / ".venv" / nome)
    return sys.executable


@lru_cache(1)
def motivo_indisponivel() -> str | None:
    """Por que este servidor não calcula, ou None. Só confere arquivos e pacotes: não roda conta nenhuma."""
    faltam = [n for n in ("src/impacto_painel.py", "modelos/terreno_v2.npz", "modelos/calibracao_mancha.json")
              if not (PASTA_V2 / n).exists()]
    if faltam:
        return "os arquivos do modelo não estão neste servidor"
    codigo = ("import importlib.util as u, sys; "
              "sys.exit(any(u.find_spec(m) is None for m in ('numpy', 'pandas', 'geopandas', 'rasterio', 'scipy')))")
    try:
        r = subprocess.run([python_v2(), "-c", codigo], capture_output=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return "o Python do modelo não abriu neste servidor"
    return "os pacotes do modelo não estão instalados neste servidor" if r.returncode else None


@lru_cache(1)
def versao_dos_arquivos() -> str:
    """Muda quando o terreno, a calibração ou a conta mudam: o cache antigo deixa de valer."""
    h = hashlib.sha256()
    for nome in ("modelos/terreno_v2.npz", "modelos/calibracao_mancha.json", "src/manchas.py", "src/nucleo.py"):
        h.update((PASTA_V2 / nome).read_bytes())
    return h.hexdigest()[:16]


def _chave(pedido: dict) -> str:
    return hashlib.sha256(json.dumps([versao_dos_arquivos(), pedido], sort_keys=True).encode()).hexdigest()


def _executar(pedidos: list[dict]) -> list[dict]:
    try:
        with _trava:
            r = subprocess.run([python_v2(), "src/impacto_painel.py"], cwd=PASTA_V2, text=True, capture_output=True,
                               input=json.dumps({"pedidos": pedidos}), timeout=LIMITE_S)
    except subprocess.TimeoutExpired as erro:
        raise MotorIndisponivel(f"o cálculo passou de {LIMITE_S} s") from erro
    except OSError as erro:
        raise MotorIndisponivel(str(erro)) from erro
    if r.returncode != 0:
        ultima = (r.stderr.strip().splitlines() or ["sem mensagem"])[-1]
        raise MotorIndisponivel(ultima[:300])
    return json.loads(r.stdout)


def calcular(db: Session, pedidos: list[dict]) -> list[dict]:
    """Um resultado por pedido {nivel, regua, cenario, chuva_mm, bombas}. Grava o cache na sessão (sem commit)."""
    pedidos = [
        {"nivel": round(float(p["nivel"]), 3), "regua": p["regua"], "cenario": p["cenario"],
         "chuva_mm": round(float(p.get("chuva_mm") or 0), 1),
         "bombas": None if p.get("bombas") is None else round(float(p["bombas"]), 3)}
        for p in pedidos
    ]
    chaves = [_chave(p) for p in pedidos]
    achados = {c: g.resultado for c in set(chaves) if (g := db.get(CalculoMotor, c)) is not None}
    faltam = {c: p for c, p in zip(chaves, pedidos) if c not in achados}
    if faltam:
        for (chave, pedido), resultado in zip(faltam.items(), _executar(list(faltam.values()))):
            if "erro" in resultado:
                raise PedidoInvalido(resultado["erro"])
            db.merge(CalculoMotor(chave=chave, parametros=pedido, resultado=resultado))
            achados[chave] = resultado
        db.flush()
    return [achados[c] for c in chaves]


def mancha_geojson(resultado: dict) -> dict:
    """Mancha do resultado como FeatureCollection, com a ação que a profundidade indica."""
    return {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "geometry": m["geometry"],
             "properties": {"acao": PROFUNDIDADE_PARA_ACAO[m["profundidade"]], "profundidade": m["profundidade"],
                            "area_km2": m["area_km2"]}}
            for m in resultado.get("mancha", [])
        ],
    }


def _diferenca(antes: float, depois: float) -> dict:
    """Percentual só quando há base: de 0 para qualquer número não existe porcentagem."""
    return {"antes": antes, "depois": depois, "absoluta": round(depois - antes, 1),
            "percentual": round(100 * (depois - antes) / antes, 1) if antes else None}


def comparar(a: dict, b: dict) -> dict:
    """Diferenças de b em relação a a: domicílios, área, microrregiões e infraestrutura."""
    area = lambda r: round(sum(m["area_km2"] for m in r.get("mancha", [])), 3)
    nomes = lambda r, campo: {i["nome"] for i in r[campo]}
    por_codigo = [{m["codigo"]: m for m in r["microrregioes"]} for r in (a, b)]
    microrregioes = []
    for codigo in {**por_codigo[0], **por_codigo[1]}:
        antes, depois = (p.get(codigo, {}).get("domicilios", 0) for p in por_codigo)
        if round(antes) != round(depois):
            nome = (por_codigo[1].get(codigo) or por_codigo[0][codigo])["nome"]
            microrregioes.append({"codigo": codigo, "nome": nome, **_diferenca(antes, depois)})
    return {
        "domicilios": _diferenca(a["domicilios"], b["domicilios"]),
        "area_km2": _diferenca(area(a), area(b)),
        "microrregioes": sorted(microrregioes, key=lambda m: -abs(m["absoluta"])),
        "infraestrutura": {"entram": sorted(nomes(b, "infraestrutura") - nomes(a, "infraestrutura")),
                           "saem": sorted(nomes(a, "infraestrutura") - nomes(b, "infraestrutura"))},
    }


def para_api(resultado: dict) -> dict:
    """O resultado com a mancha pronta para o mapa."""
    return {**{k: v for k, v in resultado.items() if k != "mancha"}, "areas": mancha_geojson(resultado)}
