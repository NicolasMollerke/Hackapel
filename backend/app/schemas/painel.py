"""Respostas montadas para o painel da Defesa Civil (dashboard/)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.models.execucao import StatusExecucao
from app.models.mare import NivelAlertaTempo
from app.models.previsao import CenarioDique, StatusPrevisao
from app.schemas.mare import ExecucaoSaida
from app.schemas.previsao import PrevisaoSaida


class ReguaAtual(BaseModel):
    valor_m: Decimal | None
    medido_em: datetime | None  # horário da MEDIÇÃO; nulo se não foi registrado
    fonte: str | None
    referencia: str | None = None
    qualidade: str | None = None
    # "leitura": última leitura de leituras_nivel; "execucao": régua usada na execução
    # (quando ainda não há leitura cadastrada).
    origem: Literal["leitura", "execucao"]


class PorCenario(BaseModel):
    resiste: int | None
    falha: int | None


class Faixa(BaseModel):
    min: int | None
    max: int | None


class FaixaPorCenario(BaseModel):
    resiste: Faixa
    falha: Faixa


class PrevisaoCurta(BaseModel):
    id: int
    status: StatusPrevisao


class PrevisoesPorCenario(BaseModel):
    resiste: PrevisaoCurta | None
    falha: PrevisaoCurta | None


class HorizonteResumo(BaseModel):
    horizonte_dias: int
    nivel_min_m: float
    nivel_central_m: float
    nivel_max_m: float
    domicilios_central: PorCenario
    # do nível mínimo ao máximo da faixa (não cresce com o horizonte: é incerteza)
    domicilios_faixa: FaixaPorCenario
    previsoes: PrevisoesPorCenario


class Referencia2024(BaseModel):
    regua_m: float
    domicilios: int


class ExecucaoResumo(BaseModel):
    id: int
    iniciada_em: datetime
    finalizada_em: datetime | None
    status: StatusExecucao
    mensagem: str | None
    versao_modelo: str | None
    etapa_erro: str | None = None


class Saturacao(BaseModel):
    chuva_7d_mm: float | None = None
    chuva_30d_mm: float | None = None
    chuva_60d_mm: float | None = None
    alerta: bool | None = None
    regra: str | None = None
    erro: str | None = None  # o modelo não conseguiu calcular (o resto continua valendo)


class AvisoDique(BaseModel):
    ativo: bool
    horizonte_dias: int | None  # horizonte com a maior diferença entre os cenários
    domicilios_resiste: int | None
    domicilios_falha: int | None
    criterio: str
    nota_modelo: str | None  # texto do modelo sobre o cenário sem dique, quando ele se aplica


class PainelResumo(BaseModel):
    regua: ReguaAtual  # leitura mais recente na mesma régua da previsão
    regua_previsao: ReguaAtual  # a leitura que alimentou a previsão
    execucao: ExecucaoResumo  # a mais recente (pode ter terminado com erro)
    dados_execucao_id: int  # execução (com sucesso) de onde vêm os números
    versao_modelo: str | None
    gerado_em: datetime | None
    previsao_tempo_baixada_em: datetime | None
    domicilios_hoje: PorCenario
    horizontes: list[HorizonteResumo]
    referencia_2024: Referencia2024
    pendentes: int
    saturacao: Saturacao
    aviso_dique: AvisoDique


class DiaTempo(BaseModel):
    dia: date
    chuva_mm: float | None
    chuva_max_1h_mm: float | None
    rajada_kmh: float | None
    temp_max_c: float | None
    temp_min_c: float | None
    prob_trovoada: float | None  # 0 a 1 (escore experimental do modelo)
    pior_nivel: NivelAlertaTempo | None


class PrevisaoCenario(BaseModel):
    id: int
    cenario_dique: CenarioDique
    status: StatusPrevisao
    domicilios_atingidos: int | None


class PrevisaoAtual(BaseModel):
    previsao: PrevisaoSaida
    validada: bool  # a própria previsão foi aprovada ou ajustada
    execucao: ExecucaoSaida
    domicilios: PorCenario  # nível central do mesmo horizonte, nos dois cenários
    cenarios: list[PrevisaoCenario]  # as previsões do mesmo horizonte (resiste e falha)
