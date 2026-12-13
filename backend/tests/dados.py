"""Objetos de teste no formato real (painel.json do MARÉ 1.2 com a régua em 2,0 m)."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from app.models.execucao import ExecucaoModelo, StatusExecucao
from app.models.leitura import EstacaoNivel, LeituraNivel
from app.models.previsao import CenarioDique, OrigemPrevisao, Previsao, StatusPrevisao

AGORA = datetime(2026, 12, 12, 21, 58, tzinfo=timezone.utc)


def painel(hoje: date | None = None, **troca) -> dict:
    hoje = hoje or date(2026, 12, 12)
    dias = [(hoje + timedelta(days=i)).isoformat() for i in range(7)]
    p = {
        "modelo": "MARÉ modelo 1.2",
        "gerado_em": "2026-12-12T18:58-03:00",
        "regua_atual": {"valor_m": 2.0, "fonte": "informada pela Defesa Civil"},
        "horizontes": [
            {"horizonte_dias": 0, "nivel_central_m": 2.0, "nivel_min_m": 2.0, "nivel_max_m": 2.0,
             "domicilios": {"min_resiste": 1725, "min_falha": 1725, "central_resiste": 1725,
                            "central_falha": 1725, "max_resiste": 1725, "max_falha": 1725}},
            {"horizonte_dias": 1, "nivel_central_m": 2.0, "nivel_min_m": 1.87, "nivel_max_m": 2.11,
             "domicilios": {"min_resiste": 1058, "min_falha": 1058, "central_resiste": 1725,
                            "central_falha": 1725, "max_resiste": 2261, "max_falha": 2262}},
            {"horizonte_dias": 2, "nivel_central_m": 2.0, "nivel_min_m": 1.82, "nivel_max_m": 2.21,
             "domicilios": {"min_resiste": 3, "min_falha": 3, "central_resiste": 1725,
                            "central_falha": 1725, "max_resiste": 2702, "max_falha": 2731}},
            {"horizonte_dias": 3, "nivel_central_m": 2.0, "nivel_min_m": 1.78, "nivel_max_m": 2.23,
             "domicilios": {"min_resiste": 3, "min_falha": 3, "central_resiste": 1725,
                            "central_falha": 1725, "max_resiste": 2785, "max_falha": 2820}},
        ],
        "alertas": [
            a
            for i, d in enumerate(dias)
            for a in (
                {"dia": d, "ameaca": "Chuva forte", "nivel": "verde", "valor": 1.0 + i,
                 "detalhe": f"{1 + i} mm no dia, pico de 1 mm/h"},
                {"dia": d, "ameaca": "Ventania", "nivel": "verde", "valor": 42.0, "detalhe": "rajada"},
                {"dia": d, "ameaca": "Tempestade / raios", "nivel": "laranja" if i == 2 else "verde",
                 "valor": 0.8 if i == 2 else 0.07, "detalhe": "trovoada"},
                {"dia": d, "ameaca": "Granizo", "nivel": "verde", "valor": 0.0, "detalhe": "granizo"},
                {"dia": d, "ameaca": "Calor", "nivel": "verde", "valor": 25.4, "detalhe": "maxima 25 C"},
                {"dia": d, "ameaca": "Frio", "nivel": "verde", "valor": 19.6, "detalhe": "minima 20 C"},
                {"dia": d, "ameaca": "Acumulado de chuva (cheias)", "nivel": "verde", "valor": 32.0,
                 "detalhe": "32 mm em 7 dias"},
            )
        ],
        "pior_nivel_por_dia": {d: ("laranja" if i == 2 else "verde") for i, d in enumerate(dias)},
        "enchente": {
            "referencia_2024": {"regua_m": 3.12, "domicilios_cadastrados": 10680},
            "aviso_sem_dique": {"texto": "O cenário sem dique é pessimista.", "nivel_informado_acima": False},
        },
        "saturacao_chuva": {"chuva_7d_mm": 31.4, "chuva_30d_mm": 74.0, "chuva_60d_mm": 154.0,
                            "blocos_indice_alto": 0, "alerta": False,
                            "regra": "vira alerta só com a régua a partir de 2.0 m"},
    }
    p.update(troca)
    return p


def execucao(id=1, status=StatusExecucao.sucesso, painel_json=None) -> ExecucaoModelo:
    e = ExecucaoModelo(
        id=id, iniciada_em=AGORA, finalizada_em=AGORA, versao_modelo="MARÉ modelo 1.2",
        regua_m=Decimal("2.00"), fonte_regua="informada pela Defesa Civil", status=status,
        mensagem="8 previsões pendentes importadas.", previsao_tempo_baixada_em=AGORA,
    )
    e.painel = painel_json
    return e


def previsoes(execucao_id=1, primeiro_id=10) -> list[Previsao]:
    saida = []
    for h in range(4):
        for j, cenario in enumerate(CenarioDique):
            saida.append(Previsao(
                id=primeiro_id + 2 * h + j, criada_em=AGORA, horizonte_horas=24 * h, horizonte_dias=h,
                nivel_canal_m=Decimal("2.00"), nivel_min_m=Decimal("1.87"), nivel_max_m=Decimal("2.11"),
                cenario_dique=cenario, cenario="A" if cenario == CenarioDique.resiste else "D",
                tipo_impacto="distribuicao", domicilios_atingidos=1725 if cenario == CenarioDique.resiste else 1800,
                entradas={"regua_m": 2.0}, status=StatusPrevisao.pendente, previsao_origem_id=None,
                origem=OrigemPrevisao.modelo_mare, execucao_id=execucao_id, simulacao=False,
            ))
    return saida


def leitura(nivel="2.35", medido_em=AGORA) -> LeituraNivel:
    return LeituraNivel(id=7, estacao=EstacaoNivel.canal_sao_goncalo, nivel_m=Decimal(nivel),
                        medido_em=medido_em, fonte="Defesa Civil", observacao=None, referencia="porto",
                        qualidade="informada")
