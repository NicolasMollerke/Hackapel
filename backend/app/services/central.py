"""Monta a rodada completa para a central (consulta interna por ID)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.execucao import ExecucaoModelo
from app.models.microrregiao import Microrregiao
from app.models.previsao import CENARIOS, Previsao


def _f(valor) -> float | None:
    return None if valor is None else float(valor)


def montar_rodada(execucao: ExecucaoModelo, painel: dict | None, previsoes: list[Previsao]) -> dict:
    """Horizontes em horas, com os cenários da saída original; os ajustes aparecem em `derivada_id`."""
    v2 = (painel or {}).get("v2") or {}
    derivadas = {p.previsao_origem_id: p.id for p in previsoes if p.previsao_origem_id}
    horizontes: dict[int, dict] = {}
    for p in previsoes:
        if p.previsao_origem_id:
            continue
        faixa = (p.entradas or {}).get("domicilios_faixa") or {}  # v1: guardada só aqui
        h = horizontes.setdefault(p.horizonte_horas, {
            "horizonte_horas": p.horizonte_horas, "alvo_em": p.alvo_em,
            "nivel": {"p05": _f(p.nivel_min_m), "p50": _f(p.nivel_canal_m), "p95": _f(p.nivel_max_m)},
            "prob_atencao": _f(p.prob_atencao), "chuva_24h_mm": _f(p.chuva_24h_mm),
            "confiabilidade": p.confiabilidade, "cobertura_em_cheia": (p.detalhes or {}).get("cobertura_em_cheia"),
            "cenarios": {},
        })
        h["cenarios"][p.cenario] = {
            "previsao_id": p.id, "nome": CENARIOS.get(p.cenario, p.cenario), "status": p.status,
            "domicilios": {"p05": p.domicilios_p05 if p.domicilios_p05 is not None else faixa.get("min"),
                           "p50": p.domicilios_atingidos,
                           "p95": p.domicilios_p95 if p.domicilios_p95 is not None else faixa.get("max")},
            "esperado": _f(p.domicilios_esperado), "derivada_id": derivadas.get(p.id),
        }
    return {
        "execucao": execucao, "cota_atencao_m": v2.get("cota_atencao_m"), "avisos": v2.get("avisos") or [],
        "limites": v2.get("limites") or [], "do_v1": v2.get("do_v1") or [],
        "estado_protecao": v2.get("estado_protecao"), "modelo_nivel": v2.get("modelo_nivel"),
        "horizontes": [horizontes[h] for h in sorted(horizontes)],
    }


def detalhes_da_previsao(db: Session, previsao: Previsao) -> dict:
    d = previsao.detalhes or {}
    ids = dict(db.execute(select(Microrregiao.codigo, Microrregiao.id)).all())
    return {
        "previsao_id": previsao.id, "tipo_impacto": previsao.tipo_impacto, "nota": d.get("nota"),
        "microrregioes": [{**m, "id": ids.get(m["codigo"])} for m in d.get("microrregioes", [])],
        "infraestrutura": d.get("infraestrutura", []),
    }
