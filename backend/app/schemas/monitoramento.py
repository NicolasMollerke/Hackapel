from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.schemas.leitura import LeituraSaida


class EstadoEntrada(BaseModel):
    diques: Literal["operando", "parcial", "excedida", "falha_informada", "desconhecido"]
    bombas_fracao: float | None = Field(None, ge=0, le=1)
    fonte: str = Field(min_length=3, max_length=200)
    registrado_em: AwareDatetime
    validade_h: int = Field(12, ge=1, le=72)
    observacoes: str | None = Field(None, max_length=2000)
    simulado: bool = False


class EstadoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    diques: str
    bombas_fracao: float | None
    fonte: str
    registrado_em: datetime
    validade_h: int
    observacoes: str | None
    simulado: bool
    agente_nome: str
    criado_em: datetime


class EstadoVigente(BaseModel):
    diques: str
    cenario: str
    bombas_fracao_disponivel: float | None
    fonte: str | None
    registrado_em: datetime | None
    avisos: list[str]
    registro_id: int | None


class Diques(BaseModel):
    vigente: EstadoVigente
    historico: list[EstadoSaida]


class Variacao(BaseModel):
    horas: int
    medido_em: datetime | None
    variacao_m: float | None  # nula quando não há medição a até 30 min do horário


class VariacoesRegua(BaseModel):
    referencia: str
    ultima: LeituraSaida | None
    variacoes: list[Variacao]


class ParPrevisto(BaseModel):
    execucao_id: int
    versao_modelo: str | None
    emitida_em: datetime
    horizonte_horas: int
    alvo_em: datetime
    p05: float
    p50: float
    p95: float
    nivel_na_emissao: float | None
    observado_m: float | None
    erro_m: float | None
    dentro_da_faixa: bool | None


class QualidadeEntrada(BaseModel):
    motivo: str = Field(min_length=3, max_length=500)
