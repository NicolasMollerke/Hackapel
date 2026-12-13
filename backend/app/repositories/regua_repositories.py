"""Variação da régua e comparação das previsões com a medição posterior, sempre na mesma régua."""

from bisect import bisect_left
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.execucao import ExecucaoModelo, StatusExecucao
from app.models.leitura import EstacaoNivel, LeituraNivel

TOLERANCIA = timedelta(minutes=30)
JANELAS_H = (1, 3, 6, 12, 24)


def serie(db: Session, referencia: str, desde: datetime) -> list[LeituraNivel]:
    """Leituras usáveis (sem as suspeitas) da régua, da mais antiga para a mais nova."""
    return list(db.scalars(
        select(LeituraNivel).where(
            LeituraNivel.estacao == EstacaoNivel.canal_sao_goncalo, LeituraNivel.referencia == referencia,
            LeituraNivel.qualidade.is_distinct_from("suspeita"), LeituraNivel.medido_em >= desde,
        ).order_by(LeituraNivel.medido_em, LeituraNivel.id)))


def mais_proxima(leituras: list[LeituraNivel], quando: datetime) -> LeituraNivel | None:
    """A leitura a até 30 min do horário pedido. Não interpola: sem medição perto, não há valor."""
    i = bisect_left(leituras, quando, key=lambda l: l.medido_em)
    perto = min(leituras[max(i - 1, 0):i + 1], key=lambda l: abs(l.medido_em - quando), default=None)
    return perto if perto and abs(perto.medido_em - quando) <= TOLERANCIA else None


def variacoes(db: Session, referencia: str, agora: datetime) -> dict:
    ultima = db.scalars(
        select(LeituraNivel).where(
            LeituraNivel.estacao == EstacaoNivel.canal_sao_goncalo, LeituraNivel.referencia == referencia,
            LeituraNivel.qualidade.is_distinct_from("suspeita"), LeituraNivel.medido_em <= agora,
        ).order_by(LeituraNivel.medido_em.desc(), LeituraNivel.id.desc()).limit(1)).first()
    if ultima is None:
        return {"referencia": referencia, "ultima": None, "variacoes": []}
    leituras = serie(db, referencia, ultima.medido_em - timedelta(hours=max(JANELAS_H) + 1))
    saida = []
    for h in JANELAS_H:
        antes = mais_proxima(leituras, ultima.medido_em - timedelta(hours=h))
        saida.append({"horas": h, "medido_em": antes.medido_em if antes else None,
                      "variacao_m": float(ultima.nivel_m - antes.nivel_m) if antes else None})
    return {"referencia": referencia, "ultima": ultima, "variacoes": saida}


def comparacao(db: Session, referencia: str, limite: int = 60) -> list[dict]:
    """Cada nível previsto pelo v2 ao lado da medição no horário alvo (nula enquanto não existe).

    Lê execucoes_modelo.resumo: funciona também para rodadas cujos detalhes já foram limpos.
    """
    execucoes = db.scalars(
        select(ExecucaoModelo).where(ExecucaoModelo.status == StatusExecucao.sucesso,
                                     ExecucaoModelo.referencia == referencia)
        .order_by(ExecucaoModelo.iniciada_em.desc()).limit(limite)).all()
    previstos = []
    for e in execucoes:
        resumo = e.resumo or {}
        for p in resumo.get("nivel_previsto") or []:
            if p["horizonte_horas"]:  # 0 h é a própria leitura
                previstos.append((e, resumo, p, datetime.fromisoformat(p["alvo"])))
    if not previstos:
        return []
    leituras = serie(db, referencia, min(alvo for *_, alvo in previstos) - TOLERANCIA)
    saida = []
    for e, resumo, p, alvo in previstos:
        medida = mais_proxima(leituras, alvo)
        # Só conta medição que chegou depois da emissão: nunca avalia com dado que o modelo já tinha.
        if medida and medida.medido_em <= e.iniciada_em:
            medida = None
        observado = float(medida.nivel_m) if medida else None
        saida.append({
            "execucao_id": e.id, "versao_modelo": e.versao_modelo, "emitida_em": resumo.get("emitida_em") or e.iniciada_em,
            "horizonte_horas": p["horizonte_horas"], "alvo_em": alvo, "p05": p["p05"], "p50": p["p50"], "p95": p["p95"],
            "nivel_na_emissao": float(e.regua_m) if e.regua_m is not None else None, "observado_m": observado,
            "erro_m": round(p["p50"] - observado, 3) if observado is not None else None,
            "dentro_da_faixa": p["p05"] <= observado <= p["p95"] if observado is not None else None,
        })
    return saida
