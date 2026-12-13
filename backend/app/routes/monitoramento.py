"""Monitoramento interno: diques, régua, camadas do mapa e faixas de probabilidade."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.agente import Agente
from app.models.leitura import LeituraNivel, Referencia
from app.models.previsao import OrigemPrevisao, Previsao
from app.models.protecao import EstadoProtecao
from app.repositories import regua_repositories as regua
from app.schemas.leitura import LeituraSaida
from app.schemas.monitoramento import (
    Diques, EstadoEntrada, EstadoSaida, ParPrevisto, QualidadeEntrada, VariacoesRegua,
)
from app.services import acesso, motor, protecao

router = APIRouter(tags=["monitoramento"], dependencies=[Depends(acesso.consulta)])

CAMADAS = motor.PASTA_V2 / "resultados" / "app" / "camadas.json"


@router.get("/camadas")
def camadas():
    """Observado em maio/2024 (Prefeitura, UFPel e satélite) e infraestrutura. Gerado por ML/v2/src/camadas.py."""
    if not CAMADAS.exists():
        raise HTTPException(status_code=404, detail="Camadas não geradas (ML/v2/src/camadas.py)")
    return FileResponse(CAMADAS, media_type="application/json", headers={"Cache-Control": "private, max-age=3600"})


@router.get("/previsoes/{previsao_id}/faixas")
def faixas_da_previsao(previsao_id: int, db: Session = Depends(get_db)):
    """A mancha nos níveis P05, P50 e P95 da previsão, no mesmo cenário. Quem alaga já no P05 alaga em quase
    toda a faixa prevista; quem só alaga no P95, na parte alta dela. Vale SE o cenário acontecer."""
    previsao = db.get(Previsao, previsao_id)
    if previsao is None:
        raise HTTPException(status_code=404, detail="Previsão não encontrada")
    if previsao.cenario in (None, "G") or previsao.origem != OrigemPrevisao.modelo_mare or not previsao.referencia:
        raise HTTPException(status_code=409, detail="Esta previsão não tem mapa próprio")
    if previsao.nivel_min_m is None or previsao.nivel_max_m is None:
        raise HTTPException(status_code=409, detail="Previsão ajustada tem um nível só, sem faixa")
    detalhes = previsao.entradas or {}
    comum = {"regua": previsao.referencia, "cenario": previsao.cenario, "chuva_mm": previsao.chuva_24h_mm or 0,
             "bombas": detalhes.get("bombas")}
    niveis = {"p05": previsao.nivel_min_m, "p50": previsao.nivel_canal_m, "p95": previsao.nivel_max_m}
    resultados = motor.calcular(db, [{**comum, "nivel": n} for n in niveis.values()])
    db.commit()  # só o cache
    return {k: {"nivel_m": float(niveis[k]), "domicilios": r["domicilios"], "areas": motor.mancha_geojson(r)}
            for k, r in zip(niveis, resultados)}


# ---- Diques e bombas


@router.get("/diques", response_model=Diques)
def estado_dos_diques(db: Session = Depends(get_db)):
    historico = db.scalars(select(EstadoProtecao).order_by(EstadoProtecao.id.desc()).limit(200)).all()
    return {"vigente": protecao.vigente(db), "historico": historico}


@router.post("/diques", response_model=EstadoSaida, status_code=201)
def informar_diques(
    entrada: EstadoEntrada, db: Session = Depends(get_db), agente: Agente = Depends(acesso.revisao)
):
    """Registra o que foi visto em campo (ou um exercício, com simulado=true, que nunca vai para o modelo)."""
    if entrada.registrado_em > datetime.now(timezone.utc) + timedelta(minutes=5):
        raise HTTPException(status_code=422, detail="O horário da observação está no futuro")
    registro = EstadoProtecao(**entrada.model_dump(), agente_id=agente.id, agente_nome=agente.nome)
    db.add(registro)
    db.flush()
    acesso.auditar(db, agente, "estado_diques", "protecao", registro.id, diques=entrada.diques,
                   bombas=entrada.bombas_fracao, fonte=entrada.fonte, simulado=entrada.simulado)
    db.commit()
    return registro


# ---- Régua


@router.get("/regua/variacoes", response_model=VariacoesRegua)
def variacoes_da_regua(referencia: Referencia = Referencia.eclusa, db: Session = Depends(get_db)):
    """Quanto o nível mudou em 1, 3, 6, 12 e 24 h até a última medição desta régua."""
    return regua.variacoes(db, referencia.value, datetime.now(timezone.utc))


@router.get("/regua/comparacao", response_model=list[ParPrevisto])
def previsto_e_medido(referencia: Referencia = Referencia.eclusa, db: Session = Depends(get_db)):
    """Níveis previstos nas rodadas anteriores e o que a mesma régua mediu no horário alvo."""
    return regua.comparacao(db, referencia.value)


@router.post("/leituras/{leitura_id}/suspeita", response_model=LeituraSaida)
def marcar_suspeita(
    leitura_id: int, entrada: QualidadeEntrada, db: Session = Depends(get_db),
    agente: Agente = Depends(acesso.revisao),
):
    """Tira a leitura dos cálculos sem apagar: o valor continua no histórico, com quem marcou e por quê."""
    leitura = db.get(LeituraNivel, leitura_id)
    if leitura is None:
        raise HTTPException(status_code=404, detail="Leitura não encontrada")
    acesso.auditar(db, agente, "leitura_suspeita", "leitura", leitura.id, motivo=entrada.motivo.strip(),
                   qualidade_anterior=leitura.qualidade)
    leitura.qualidade = "suspeita"
    db.commit()
    return leitura
