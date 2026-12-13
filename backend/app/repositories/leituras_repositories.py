from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.leitura import EstacaoNivel, LeituraNivel


def ultima(db: Session, estacao: EstacaoNivel) -> LeituraNivel | None:
    """Leitura mais recente da estação (usa o índice estacao + medido_em)."""
    consulta = (
        select(LeituraNivel)
        .where(LeituraNivel.estacao == estacao)
        .order_by(LeituraNivel.medido_em.desc())
        .limit(1)
    )
    return db.scalars(consulta).first()


def ultima_compativel(db: Session, referencia: str | None, estacao=EstacaoNivel.canal_sao_goncalo) -> LeituraNivel | None:
    """Leitura mais recente na MESMA régua (cada régua tem seu zero). Sem régua conhecida, nenhuma serve."""
    if not referencia:
        return None
    return db.scalars(
        select(LeituraNivel)
        .where(LeituraNivel.estacao == estacao, LeituraNivel.referencia == referencia,
               LeituraNivel.qualidade.is_distinct_from("suspeita"))
        .order_by(LeituraNivel.medido_em.desc(), LeituraNivel.id.desc())
        .limit(1)
    ).first()


def registrar_ana(db: Session, dados: dict) -> int:
    """Grava a série da ANA sem repetir medições (chave: fonte, estação e horário). Sem commit."""
    chaves = {f"ana:{dados['estacao']}:{t}": (datetime.fromisoformat(t), v) for t, v in dados["leituras"]}
    if not chaves:
        return 0
    desde = min(t for t, _ in chaves.values())
    existentes = set(db.scalars(
        select(LeituraNivel.chave_origem).where(LeituraNivel.medido_em >= desde, LeituraNivel.chave_origem.is_not(None))
    ))
    novas = [
        LeituraNivel(
            estacao=EstacaoNivel.canal_sao_goncalo, referencia=dados["referencia"], nivel_m=Decimal(str(v)),
            medido_em=t, recebida_em=datetime.fromisoformat(dados["recebida_em"]), fonte=dados["fonte"],
            qualidade=dados.get("qualidade", "bruta"), chave_origem=chave,
        )
        for chave, (t, v) in chaves.items() if chave not in existentes
    ]
    db.add_all(novas)
    db.flush()
    return len(novas)


def criar(
    db: Session, estacao: EstacaoNivel, nivel_m, fonte: str, medido_em=None, observacao: str | None = None,
    referencia: str | None = None, agente_id: int | None = None,
) -> LeituraNivel:
    """Grava uma leitura informada por uma pessoa (medido_em padrão: agora)."""
    leitura = LeituraNivel(
        estacao=estacao,
        nivel_m=nivel_m,
        fonte=fonte,
        observacao=observacao or None,
        medido_em=medido_em or datetime.now(timezone.utc),
        recebida_em=datetime.now(timezone.utc),
        qualidade="informada",
        referencia=referencia,
        agente_id=agente_id,
    )
    db.add(leitura)
    db.commit()
    db.refresh(leitura)
    return leitura


def historico(
    db: Session, estacao: EstacaoNivel, desde: datetime, referencia: str | None = None
) -> list[LeituraNivel]:
    """Leituras da estação a partir de `desde`, da mais antiga para a mais recente."""
    consulta = (
        select(LeituraNivel)
        .where(LeituraNivel.estacao == estacao, LeituraNivel.medido_em >= desde)
        .order_by(LeituraNivel.medido_em, LeituraNivel.id)
    )
    if referencia is not None:
        consulta = consulta.where(LeituraNivel.referencia == referencia)
    return list(db.scalars(consulta))
