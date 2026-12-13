"""Limpa as execuções antigas do modelo MARÉ para o banco não crescer sem parar.

Uso (na pasta backend, com o .venv ativo):
    python -m scripts.limpar_banco                 # execuções com mais de 30 dias
    python -m scripts.limpar_banco --dias 60 --dry-run
    python -m scripts.limpar_banco --tamanhos      # só mostra o tamanho das tabelas

Para cada execução com mais de --dias dias, ainda não limpa, em que nenhuma previsão foi
revisada (aprovada, ajustada ou rejeitada) nem é usada por algum alerta:
  1. guarda em execucoes_modelo.resumo os números principais (se ainda não estiverem lá);
  2. apaga as previsões da execução (os impactos_bairro, previsoes_manchas e
     previsoes_areas saem por ON DELETE CASCADE) e os alertas_tempo;
  3. apaga o painel (jsonb) e marca limpa_em.
A linha da execução fica (é pequena e guarda o histórico), com os níveis previstos que o
aprendizado compara com a medição posterior (resumo.nivel_previsto). Leituras, revisões,
publicações, avisos e eventos de auditoria nunca são apagados aqui. As manchas ficam: são
reaproveitadas por outras previsões com o mesmo cenário e nível.

Nas ocorrências encerradas há mais de --dias, apaga só o contato de quem pediu ajuda; o resto fica.
Tudo numa transação.
"""

import argparse
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, exists, func, select, text, update

from app.config.database import SessionLocal
from app.models.alerta import Alerta
from app.models.execucao import ExecucaoModelo
from app.models.mare import AlertaTempo, ImpactoBairro
from app.models.operacoes import Ocorrencia
from app.models.previsao import Previsao, StatusPrevisao

# Execuções com alguma previsão revisada (aprovada, ajustada ou rejeitada) ficam inteiras:
# a revisão (tabela revisoes) é o registro da decisão da Defesa Civil.

# Tamanho de cada tabela do app, com índices e TOAST (o mesmo SQL do --tamanhos).
SQL_TAMANHOS = """
SELECT c.relname AS tabela,
       pg_size_pretty(pg_total_relation_size(c.oid)) AS tamanho,
       pg_total_relation_size(c.oid) AS bytes,
       c.reltuples::bigint AS linhas_aprox
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relname <> 'spatial_ref_sys'
ORDER BY pg_total_relation_size(c.oid) DESC
"""


def resumo_do_banco(db, execucao_id: int) -> dict:
    """Mesmo formato do resumo gravado pelo importar_motor, calculado a partir do banco."""
    previsoes = db.scalars(
        select(Previsao).where(Previsao.execucao_id == execucao_id).order_by(Previsao.horizonte_dias, Previsao.id)
    ).all()
    bairros = dict(
        db.execute(
            select(ImpactoBairro.previsao_id, func.count())
            .where(ImpactoBairro.previsao_id.in_([p.id for p in previsoes]))
            .group_by(ImpactoBairro.previsao_id)
        ).all()
    )
    alertas = db.scalars(select(AlertaTempo).where(AlertaTempo.execucao_id == execucao_id)).all()
    return {
        "previsoes": [
            {"horizonte_horas": p.horizonte_horas, "horizonte_dias": p.horizonte_dias, "cenario": p.cenario,
             "cenario_dique": p.cenario_dique.value if p.cenario_dique else None,  # só A e D têm
             "nivel_canal_m": float(p.nivel_canal_m) if p.nivel_canal_m is not None else None,
             "nivel_min_m": float(p.nivel_min_m) if p.nivel_min_m is not None else None,
             "nivel_max_m": float(p.nivel_max_m) if p.nivel_max_m is not None else None,
             "domicilios_atingidos": p.domicilios_atingidos, "bairros_atingidos": bairros.get(p.id, 0)}
            for p in previsoes
        ],
        "alertas_tempo_por_nivel": dict(Counter(a.nivel.value for a in alertas)),
        "alertas_tempo_nao_verdes": [
            {"dia": a.dia.isoformat(), "ameaca": a.ameaca, "nivel": a.nivel.value}
            for a in alertas if a.nivel.value != "verde"
        ],
    }


def candidatas(db, dias: int) -> list[ExecucaoModelo]:
    limite = datetime.now(timezone.utc) - timedelta(days=dias)
    revisada = exists().where(Previsao.execucao_id == ExecucaoModelo.id, Previsao.status != StatusPrevisao.pendente)
    usada_em_alerta = exists().where(Previsao.execucao_id == ExecucaoModelo.id, Alerta.previsao_id == Previsao.id)
    return list(
        db.scalars(
            select(ExecucaoModelo)
            .where(ExecucaoModelo.iniciada_em < limite, ExecucaoModelo.limpa_em.is_(None))
            .where(~revisada, ~usada_em_alerta)
            .order_by(ExecucaoModelo.iniciada_em)
        )
    )


def limpar(dias: int, dry_run: bool) -> int:
    with SessionLocal() as db:
        execucoes = candidatas(db, dias)
        print(f"{len(execucoes)} execuções com mais de {dias} dias para limpar.")
        totais = Counter()
        for ex in execucoes:
            ids = list(db.scalars(select(Previsao.id).where(Previsao.execucao_id == ex.id)))
            if ex.resumo is None:
                ex.resumo = resumo_do_banco(db, ex.id)
            totais["previsoes"] += len(ids)
            totais["alertas_tempo"] += db.scalar(
                select(func.count()).select_from(AlertaTempo).where(AlertaTempo.execucao_id == ex.id)
            )
            if dry_run:
                continue
            db.execute(delete(Previsao).where(Previsao.id.in_(ids)))
            db.execute(delete(AlertaTempo).where(AlertaTempo.execucao_id == ex.id))
            ex.painel = None
            ex.limpa_em = datetime.now(timezone.utc)
        antigas = (Ocorrencia.encerrada_em < datetime.now(timezone.utc) - timedelta(days=dias), Ocorrencia.contato.is_not(None))
        contatos = db.scalar(select(func.count()).select_from(Ocorrencia).where(*antigas))
        db.execute(update(Ocorrencia).where(*antigas).values(contato=None).execution_options(synchronize_session=False))
        if dry_run:
            db.rollback()
            print(f"--dry-run: seriam apagados {contatos} contatos de ocorrências encerradas.")
            print(f"--dry-run: seriam apagadas {totais['previsoes']} previsões e "
                  f"{totais['alertas_tempo']} alertas de tempo. Nada foi gravado.")
        else:
            db.commit()
            print(f"Apagadas {totais['previsoes']} previsões e {totais['alertas_tempo']} alertas de tempo; "
                  f"resumos guardados em execucoes_modelo; {contatos} contatos de ocorrências encerradas apagados.")
    return 0


def tamanhos() -> int:
    with SessionLocal() as db:
        if db.get_bind().dialect.name != "postgresql":
            sys.exit("--tamanhos só existe no PostgreSQL.")
        linhas = db.execute(text(SQL_TAMANHOS)).all()
    total = sum(b for _, _, b, _ in linhas)
    for tabela, tamanho, _, aprox in linhas:
        print(f"  {tabela:<28} {tamanho:>10}  (~{aprox} linhas)")
    print(f"  {'TOTAL':<28} {total / 1024 / 1024:>7.1f} MB")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Limpa as execuções antigas do modelo MARÉ.")
    ap.add_argument("--dias", type=int, default=30, help="Idade mínima, em dias (padrão 30).")
    ap.add_argument("--dry-run", action="store_true", help="Só mostra o que seria apagado.")
    ap.add_argument("--tamanhos", action="store_true", help="Só mostra o tamanho das tabelas.")
    args = ap.parse_args(argv)
    if args.tamanhos:
        return tamanhos()
    return limpar(args.dias, args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
