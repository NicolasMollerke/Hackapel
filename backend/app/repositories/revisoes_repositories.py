from datetime import datetime, timezone

from sqlalchemy import insert, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.agente import Agente
from app.models.mare import previsoes_manchas
from app.models.previsao import CENARIO_PARA_DIQUE, CENARIOS, Previsao, StatusPrevisao
from app.models.revisao import DecisaoRevisao, Revisao
from app.repositories import manchas_repositories
from app.schemas.revisao import AjusteEntrada, RevisaoEntrada
from app.services import motor
from app.services.acesso import auditar

DECISAO_PARA_STATUS = {
    DecisaoRevisao.aprovar: StatusPrevisao.aprovada,
    # A original fica como "ajustada"; quem pode ser publicada é a versão derivada, já recalculada.
    DecisaoRevisao.ajustar: StatusPrevisao.ajustada,
    DecisaoRevisao.rejeitar: StatusPrevisao.rejeitada,
}


class JaRevisada(Exception):
    pass


class NaoRevisavel(Exception):
    pass


SEM_REFERENCIA = "Previsão de uma rodada antiga, anterior à atualização: rode o modelo de novo"
SEM_MAPA = "G não tem mapa próprio: escolha A a F"


def motivo_sem_ajuste(previsao: Previsao) -> str | None:
    """Por que ESTA previsão não pode ser recalculada. O servidor sem motor é outro caso (GET /capacidades)."""
    if not previsao.referencia:
        return SEM_REFERENCIA
    return None if previsao.cenario in tuple("ABCDEF") else SEM_MAPA


def calcular_ajuste(db: Session, previsao: Previsao, ajuste: AjusteEntrada) -> tuple[dict, dict, dict]:
    """(original, ajustada, diferenças). As duas no MESMO tipo de conta, o impacto de um nível fixo: a
    original no seu nível mediano. Comparar com a distribuição da rodada misturaria coisas diferentes."""
    if (motivo := motivo_sem_ajuste(previsao)) is not None:
        raise NaoRevisavel(motivo)
    bombas = (previsao.entradas or {}).get("bombas")
    base = {"nivel": previsao.nivel_canal_m, "regua": previsao.referencia, "cenario": previsao.cenario,
            "chuva_mm": previsao.chuva_24h_mm or 0, "bombas": bombas}
    novo = {
        **base,
        **({"nivel": ajuste.nivel_ajustado_m} if ajuste.nivel_ajustado_m is not None else {}),
        **({"cenario": ajuste.cenario} if ajuste.cenario else {}),
        **({"chuva_mm": ajuste.chuva_mm} if ajuste.chuva_mm is not None else {}),
        **({"bombas": ajuste.bombas} if ajuste.bombas is not None else {}),
    }
    original, ajustada = motor.calcular(db, [base, novo])
    return original, ajustada, motor.comparar(original, ajustada)


def _derivar(db: Session, previsao: Previsao, resultado: dict, entrada: RevisaoEntrada, agente: Agente) -> Previsao:
    p = resultado["parametros"]
    cenario, dique = p["cenario"], CENARIO_PARA_DIQUE.get(p["cenario"])
    ids, _ = manchas_repositories.garantir_por_chave(
        db, (previsao.entradas or {}).get("versao_modelo") or "MARÉ v2", resultado["chave"], p, resultado["mancha"],
        dique.value if dique else None)
    derivada = Previsao(
        horizonte_horas=previsao.horizonte_horas, horizonte_dias=previsao.horizonte_dias,
        nivel_canal_m=p["nivel_mm"] / 1000, nivel_min_m=None, nivel_max_m=None, cenario=cenario, cenario_dique=dique,
        domicilios_atingidos=resultado["domicilios"], tipo_impacto="condicional", status=StatusPrevisao.aprovada,
        previsao_origem_id=previsao.id, origem=previsao.origem, execucao_id=previsao.execucao_id, simulacao=False,
        referencia=previsao.referencia, emitida_em=previsao.emitida_em, alvo_em=previsao.alvo_em,
        chuva_24h_mm=p["chuva_mm"], confiabilidade=previsao.confiabilidade,
        entradas={**(previsao.entradas or {}), "nivel_mancha_m": p["nivel_mm"] / 1000, "domicilios_faixa": None,
                  "cenario_modelo": CENARIOS[cenario], "bombas": p["bombas"] if p["chuva_mm"] else None,
                  "ajuste": {"por": agente.nome, "em": datetime.now(timezone.utc).isoformat(),
                             "motivo": entrada.justificativa}},
        detalhes={"nome_cenario": CENARIOS[cenario], "microrregioes": resultado["microrregioes"],
                  "infraestrutura": resultado["infraestrutura"],
                  "nota": "Impacto de um nível fixo, ajustado pela Defesa Civil; não tem faixa P05–P95."},
    )
    db.add(derivada)
    db.flush()
    if ids:
        db.execute(insert(previsoes_manchas), [{"previsao_id": derivada.id, "mancha_id": i} for i in ids])
    return derivada


def revisar(db: Session, previsao: Previsao, entrada: RevisaoEntrada, agente: Agente) -> Revisao:
    """Grava a decisão sobre UMA previsão. No ajuste, cria também a versão derivada, na mesma transação.

    Não publica nada: isso é outra decisão (publicacoes_repositories).
    """
    if previsao.status != StatusPrevisao.pendente:
        raise JaRevisada
    if previsao.cenario == "G":
        raise NaoRevisavel("O cenário G é a faixa entre A e D. Revise A ou D")
    resultado = diferencas = None
    if entrada.decisao == DecisaoRevisao.ajustar:
        _, resultado, diferencas = calcular_ajuste(db, previsao, entrada)

    previsao_id, novo = previsao.id, DECISAO_PARA_STATUS[entrada.decisao]
    # Condicional ao status: se outra pessoa decidiu enquanto isso, nenhuma linha muda.
    mudou = db.execute(
        update(Previsao).where(Previsao.id == previsao_id, Previsao.status == StatusPrevisao.pendente)
        .values(status=novo).execution_options(synchronize_session=False)
    ).rowcount
    if mudou != 1:
        db.rollback()
        raise JaRevisada
    derivada = _derivar(db, previsao, resultado, entrada, agente) if resultado else None
    revisao = Revisao(
        previsao_id=previsao_id, decisao=entrada.decisao, justificativa=entrada.justificativa,
        revisor_nome=agente.nome, agente_id=agente.id, nivel_ajustado_m=entrada.nivel_ajustado_m,
        cenario=entrada.cenario, cenario_dique=CENARIO_PARA_DIQUE.get(entrada.cenario) if entrada.cenario else None,
        previsao_derivada_id=derivada.id if derivada else None, diferencas=diferencas,
    )
    db.add(revisao)
    auditar(db, agente, f"previsao_{novo.value}", "previsao", previsao_id, justificativa=entrada.justificativa,
            derivada_id=derivada.id if derivada else None)
    try:
        db.commit()
    except IntegrityError as erro:  # outra revisão gravada ao mesmo tempo (índice único)
        db.rollback()
        raise JaRevisada from erro
    db.refresh(revisao)
    db.refresh(previsao)
    return revisao
