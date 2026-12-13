"""Monta as respostas do painel a partir do painel.json salvo na execução e do banco.

Funções puras (sem sessão): as rotas buscam os dados e estas funções só os combinam.
"""

import re
from datetime import date, datetime, timedelta

from app.models.execucao import ExecucaoModelo
from app.models.leitura import LeituraNivel
from app.models.previsao import CenarioDique, Previsao, StatusPrevisao

# Aviso do dique: o cenário sem dique tem "bem mais" domicílios que o com dique quando
# falha >= resiste * RAZAO e falha - resiste >= DIFERENCA_MIN (no nível central de algum horizonte).
AVISO_DIQUE_RAZAO = 1.25
AVISO_DIQUE_DIFERENCA_MIN = 300

# Referência de maio/2024, usada se o painel.json não trouxer a sua.
REFERENCIA_2024 = {"regua_m": 3.12, "domicilios": 10680}

# Ameaça do painel.json (pelotas_motor.alertas) -> campo de /tempo/previsao.
AMEACA_PARA_CAMPO = {
    "Chuva forte": "chuva_mm",  # valor = chuva do dia (mm)
    "Ventania": "rajada_kmh",  # valor = rajada prevista (km/h)
    "Calor": "temp_max_c",  # valor = máxima (°C)
    "Frio": "temp_min_c",  # valor = mínima (°C)
    "Tempestade / raios": "prob_trovoada",  # valor = escore de trovoada (0 a 1)
}
# chuva_max_1h_mm: o modelo só escreve esse valor no texto de "detalhe" da Chuva forte, em mm inteiros.
PICO_1H = re.compile(r"pico de (\d+(?:[.,]\d+)?) mm/h")
CAMPOS_TEMPO = ["chuva_mm", "chuva_max_1h_mm", "rajada_kmh", "temp_max_c", "temp_min_c", "prob_trovoada"]


def _data_hora(texto) -> datetime | None:
    try:
        return datetime.fromisoformat(texto)
    except (TypeError, ValueError):
        return None


def _numero(valor) -> float | None:
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    return None if numero != numero else numero  # NaN -> None


def regua_da_execucao(execucao: ExecucaoModelo) -> dict:
    """A leitura que alimentou a previsão. Sem o horário da medição, fica nulo: o início da execução não serve."""
    return {"valor_m": execucao.regua_m, "medido_em": execucao.regua_medida_em, "fonte": execucao.fonte_regua,
            "referencia": execucao.referencia, "qualidade": execucao.qualidade_regua, "origem": "execucao"}


def regua_atual(leitura: LeituraNivel | None, execucao: ExecucaoModelo) -> dict:
    """A leitura mais recente na mesma régua da previsão; se a da previsão for mais nova (ou a única), ela."""
    if leitura is None or (execucao.regua_medida_em and leitura.medido_em < execucao.regua_medida_em):
        return regua_da_execucao(execucao)
    return {"valor_m": leitura.nivel_m, "medido_em": leitura.medido_em, "fonte": leitura.fonte,
            "referencia": leitura.referencia, "qualidade": leitura.qualidade, "origem": "leitura"}


def _por_cenario(previsoes: list[Previsao], horizonte: int) -> dict:
    achadas = {p.cenario_dique.value: p for p in previsoes
               if p.horizonte_dias == horizonte and p.cenario_dique and not p.previsao_origem_id}
    return {
        c.value: ({"id": achadas[c.value].id, "status": achadas[c.value].status} if c.value in achadas else None)
        for c in CenarioDique
    }


def esta_pendente(p: Previsao) -> bool:
    """G é só a faixa entre A e D: não se revisa, então não conta na fila."""
    return p.status == StatusPrevisao.pendente and p.cenario != "G"


def aviso_dique(horizontes: list[dict], painel: dict) -> dict:
    melhor = None
    for h in horizontes:
        r, f = h["domicilios_central"]["resiste"], h["domicilios_central"]["falha"]
        if r is None or f is None:
            continue
        if melhor is None or f - r > melhor[2] - melhor[1]:
            melhor = (h["horizonte_dias"], r, f)
    ativo = bool(melhor) and melhor[2] >= melhor[1] * AVISO_DIQUE_RAZAO and (
        melhor[2] - melhor[1] >= AVISO_DIQUE_DIFERENCA_MIN
    )
    nota = (painel.get("enchente") or {}).get("aviso_sem_dique") or {}
    return {
        "ativo": ativo,
        "horizonte_dias": melhor[0] if melhor else None,
        "domicilios_resiste": melhor[1] if melhor else None,
        "domicilios_falha": melhor[2] if melhor else None,
        "criterio": (f"sem dique >= {AVISO_DIQUE_RAZAO:g} x com dique e pelo menos "
                     f"{AVISO_DIQUE_DIFERENCA_MIN} domicílios a mais, no nível central de algum horizonte"),
        "nota_modelo": nota.get("texto") if nota.get("nivel_informado_acima") else None,
    }


def montar_resumo(
    ultima: ExecucaoModelo,
    dados: ExecucaoModelo,
    painel: dict,
    previsoes: list[Previsao],
    leitura: LeituraNivel | None,
) -> dict:
    """ultima: execução mais recente (qualquer status); dados: a mais recente com sucesso,
    com seu painel.json e suas previsões."""
    horizontes = []
    for h in sorted(painel.get("horizontes", []), key=lambda h: h["horizonte_dias"]):
        dom = h.get("domicilios", {})
        horizontes.append({
            "horizonte_dias": h["horizonte_dias"],
            "nivel_min_m": h["nivel_min_m"],
            "nivel_central_m": h["nivel_central_m"],
            "nivel_max_m": h["nivel_max_m"],
            "domicilios_central": {c.value: dom.get(f"central_{c.value}") for c in CenarioDique},
            "domicilios_faixa": {
                c.value: {"min": dom.get(f"min_{c.value}"), "max": dom.get(f"max_{c.value}")} for c in CenarioDique
            },
            "previsoes": _por_cenario(previsoes, h["horizonte_dias"]),
        })
    hoje = next((h for h in horizontes if h["horizonte_dias"] == 0), None)

    ref = (painel.get("enchente") or {}).get("referencia_2024") or {}
    saturacao = painel.get("saturacao_chuva") or {}
    if "erro" in saturacao:
        saturacao = {"erro": str(saturacao["erro"])}
    else:
        saturacao = {k: saturacao.get(k) for k in ("chuva_7d_mm", "chuva_30d_mm", "chuva_60d_mm", "alerta", "regra")}

    return {
        "regua": regua_atual(leitura, dados),
        "regua_previsao": regua_da_execucao(dados),
        "execucao": {
            "id": ultima.id, "iniciada_em": ultima.iniciada_em, "finalizada_em": ultima.finalizada_em,
            "status": ultima.status, "mensagem": ultima.mensagem, "versao_modelo": ultima.versao_modelo,
            "etapa_erro": ultima.etapa_erro,
        },
        "dados_execucao_id": dados.id,
        "versao_modelo": dados.versao_modelo or painel.get("modelo"),
        "gerado_em": _data_hora(painel.get("gerado_em")),
        "previsao_tempo_baixada_em": dados.previsao_tempo_baixada_em,
        "domicilios_hoje": hoje["domicilios_central"] if hoje else {"resiste": None, "falha": None},
        "horizontes": horizontes,
        "referencia_2024": {
            "regua_m": ref.get("regua_m", REFERENCIA_2024["regua_m"]),
            "domicilios": ref.get("domicilios_cadastrados", REFERENCIA_2024["domicilios"]),
        },
        "pendentes": sum(1 for p in previsoes if esta_pendente(p)),
        "saturacao": saturacao,
        "aviso_dique": aviso_dique(horizontes, painel),
    }


def dias_de_tempo(painel: dict, hoje: date, dias: int) -> list[dict]:
    """Valores por dia, de hoje a hoje + dias - 1, lidos dos alertas do painel.json."""
    por_dia: dict[str, dict] = {}
    for alerta in painel.get("alertas", []):
        campo = AMEACA_PARA_CAMPO.get(alerta.get("ameaca"))
        dia = por_dia.setdefault(alerta.get("dia"), dict.fromkeys(CAMPOS_TEMPO))
        if campo:
            dia[campo] = _numero(alerta.get("valor"))
        if campo == "chuva_mm" and (pico := PICO_1H.search(alerta.get("detalhe") or "")):
            dia["chuva_max_1h_mm"] = _numero(pico[1].replace(",", "."))
    pior = painel.get("pior_nivel_por_dia") or {}
    fim = hoje + timedelta(days=dias)
    saida = []
    for texto in sorted(set(por_dia) | set(pior)):
        try:
            dia = date.fromisoformat(texto)
        except (TypeError, ValueError):
            continue
        if hoje <= dia < fim:
            valores = por_dia.get(texto, dict.fromkeys(CAMPOS_TEMPO))
            saida.append({"dia": dia, **valores, "pior_nivel": pior.get(texto)})
    return saida
