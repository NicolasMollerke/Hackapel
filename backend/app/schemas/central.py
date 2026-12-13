"""Entradas e saídas da central: acesso, rodadas, publicações e simulações."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.agente import Perfil
from app.models.execucao import StatusExecucao
from app.models.leitura import Referencia
from app.models.previsao import StatusPrevisao
from app.schemas.revisao import CenarioCalculavel


class LoginEntrada(BaseModel):
    usuario: str = Field(min_length=1, max_length=60)
    senha: str = Field(min_length=1, max_length=200)


class AgenteSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    usuario: str
    nome: str
    perfil: Perfil


class SessaoSaida(BaseModel):
    token: str
    expira_em: datetime
    agente: AgenteSaida


class ExecucaoCentral(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    iniciada_em: datetime
    finalizada_em: datetime | None
    versao_modelo: str | None
    regua_m: Decimal | None
    referencia: str | None
    regua_medida_em: datetime | None
    qualidade_regua: str | None
    fonte_regua: str | None
    status: StatusExecucao
    etapa_erro: str | None
    mensagem: str | None
    previsao_tempo_baixada_em: datetime | None
    limpa_em: datetime | None


class Quantis(BaseModel):
    p05: float | None
    p50: float | None
    p95: float | None


class CenarioRodada(BaseModel):
    previsao_id: int
    nome: str
    status: StatusPrevisao
    domicilios: Quantis  # p50 é a mediana (nula em G)
    esperado: float | None  # média: não confundir com a mediana
    derivada_id: int | None  # versão ajustada pela Defesa Civil, se houver


class HorizonteRodada(BaseModel):
    horizonte_horas: int
    alvo_em: datetime | None
    nivel: Quantis
    prob_atencao: float | None
    chuva_24h_mm: float | None
    confiabilidade: str | None
    cobertura_em_cheia: float | None
    cenarios: dict[str, CenarioRodada]


class RodadaSaida(BaseModel):
    execucao: ExecucaoCentral
    cota_atencao_m: float | None
    avisos: list[str]
    limites: list[str]
    do_v1: list[str]  # partes que ainda vêm do v1
    estado_protecao: dict[str, Any] | None
    modelo_nivel: str | None
    horizontes: list[HorizonteRodada]


class MicrorregiaoImpacto(BaseModel):
    id: int | None
    codigo: str
    nome: str
    macrorregiao: str | None = None
    domicilios: float
    prob_media: float | None = None
    prof_media_m: float | None = None


class DetalhesPrevisao(BaseModel):
    previsao_id: int
    tipo_impacto: str
    nota: str | None
    microrregioes: list[MicrorregiaoImpacto]
    infraestrutura: list[dict[str, Any]]


class PublicacaoEntrada(BaseModel):
    previsao_id: int
    justificativa: str = Field(min_length=3, max_length=2000)
    validade_horas: int = Field(24, ge=1, le=168)
    confirmar: Literal[True]  # segunda confirmação, depois da prévia
    aceitar_antiga: bool = False


class RetiradaEntrada(BaseModel):
    motivo: str = Field(min_length=3, max_length=2000)
    encerrar_avisos: bool = False


class PublicacaoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    previsao_id: int
    estado: str
    justificativa: str
    agente_nome: str
    publicada_em: datetime
    valida_ate: datetime
    encerrada_em: datetime | None
    encerrada_por: str | None
    motivo_encerramento: str | None


class Capacidade(BaseModel):
    disponivel: bool
    motivo: str | None


class CapacidadesSaida(BaseModel):
    """O que este servidor calcula. Sem o ambiente do modelo, a central só mostra o que já foi gravado."""

    ajuste: Capacidade
    rodar_modelo: Capacidade
    treino: Capacidade
    detalhe: str | None = None


class SimulacaoEntrada(BaseModel):
    """Dois cenários com o mesmo nível, régua, chuva e horário."""

    nivel_m: float = Field(gt=-1, lt=5)
    referencia: Referencia
    cenario_a: CenarioCalculavel = "A"
    cenario_b: CenarioCalculavel = "D"
    chuva_mm: float = Field(0, ge=0, le=500)
    bombas: float | None = Field(None, ge=0, le=1)
