import json
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, undefer

from app.models.execucao import ExecucaoModelo, StatusExecucao
from app.models.mare import AlertaTempo, BlocoSuscetibilidade, ImpactoBairro
from app.models.previsao import OrigemPrevisao, Previsao, StatusPrevisao


def ultima_execucao(db: Session, so_sucesso: bool = False) -> ExecucaoModelo | None:
    """Execução mais recente (o painel não é carregado)."""
    consulta = select(ExecucaoModelo).order_by(ExecucaoModelo.iniciada_em.desc(), ExecucaoModelo.id.desc())
    if so_sucesso:
        consulta = consulta.where(ExecucaoModelo.status == StatusExecucao.sucesso)
    return db.scalars(consulta.limit(1)).first()


def painel(db: Session, execucao_id: int) -> dict | None | bool:
    """painel.json da execução; False se a execução não existe."""
    execucao = db.scalars(
        select(ExecucaoModelo).options(undefer(ExecucaoModelo.painel)).where(ExecucaoModelo.id == execucao_id)
    ).first()
    return False if execucao is None else execucao.painel


def impactos_bairro(db: Session, previsao_id: int) -> list[ImpactoBairro]:
    return list(
        db.scalars(
            select(ImpactoBairro)
            .where(ImpactoBairro.previsao_id == previsao_id)
            .order_by(ImpactoBairro.domicilios.desc(), ImpactoBairro.bairro)
        )
    )


def alertas_tempo(db: Session, execucao_id: int, desde: date, dias: int) -> list[AlertaTempo]:
    return list(
        db.scalars(
            select(AlertaTempo)
            .where(AlertaTempo.execucao_id == execucao_id)
            .where(AlertaTempo.dia >= desde, AlertaTempo.dia < desde + timedelta(days=dias))
            .order_by(AlertaTempo.dia, AlertaTempo.id)
        )
    )


def suscetibilidade_geojson(db: Session, versao_modelo: str) -> dict:
    linhas = db.execute(
        select(
            BlocoSuscetibilidade.id,
            BlocoSuscetibilidade.suscetibilidade,
            BlocoSuscetibilidade.imoveis,
            func.ST_AsGeoJSON(BlocoSuscetibilidade.geom, 6),
        )
        .where(BlocoSuscetibilidade.versao_modelo == versao_modelo)
        .order_by(BlocoSuscetibilidade.id)
    ).all()
    return {
        "type": "FeatureCollection",
        "versao_modelo": versao_modelo,
        "features": [
            {
                "type": "Feature",
                "id": bloco_id,
                "properties": {"suscetibilidade": float(susc), "imoveis": imoveis},
                "geometry": json.loads(geom),
            }
            for bloco_id, susc, imoveis, geom in linhas
        ],
    }


def previsoes_da_execucao(db: Session, execucao_id: int) -> list[Previsao]:
    return list(
        db.scalars(
            select(Previsao)
            .where(Previsao.execucao_id == execucao_id)
            .order_by(Previsao.horizonte_dias, Previsao.cenario_dique, Previsao.id)
        )
    )


def execucao_atual_mare(db: Session) -> int | None:
    """Execução que o painel e o app mostram: a mais recente do MARÉ com alguma previsão
    aprovada ou ajustada; se não houver, a mais recente do MARÉ (com previsões)."""
    base = (
        select(Previsao.execucao_id)
        .join(ExecucaoModelo, ExecucaoModelo.id == Previsao.execucao_id)
        .where(Previsao.origem == OrigemPrevisao.modelo_mare)
        .order_by(ExecucaoModelo.iniciada_em.desc(), ExecucaoModelo.id.desc())
        .limit(1)
    )
    validada = db.scalars(
        base.where(Previsao.status.in_([StatusPrevisao.aprovada, StatusPrevisao.ajustada]))
    ).first()
    return validada if validada is not None else db.scalars(base).first()
