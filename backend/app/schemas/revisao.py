from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.previsao import DIQUE_PARA_CENARIO, CenarioDique, StatusPrevisao
from app.models.revisao import DecisaoRevisao

CenarioCalculavel = Literal["A", "B", "C", "D", "E", "F"]


class AjusteEntrada(BaseModel):
    """O que muda no ajuste. Os campos omitidos ficam como na previsão original."""

    nivel_ajustado_m: Decimal | None = Field(None, gt=-1, lt=5, max_digits=4, decimal_places=3)
    cenario: CenarioCalculavel | None = None
    cenario_dique: CenarioDique | None = None  # nome antigo: resiste = A, falha = D
    chuva_mm: float | None = Field(None, ge=0, le=500)
    bombas: float | None = Field(None, ge=0, le=1)  # fração da capacidade de bombeamento

    @model_validator(mode="after")
    def _apelido(self):
        if self.cenario_dique is not None and self.cenario is None:
            self.cenario = DIQUE_PARA_CENARIO[self.cenario_dique]
        return self

    def vazio(self) -> bool:
        return all(v is None for v in (self.nivel_ajustado_m, self.cenario, self.chuva_mm, self.bombas))


class RevisaoEntrada(AjusteEntrada):
    """Quem revisa é o agente da sessão: o nome não vem do formulário."""

    decisao: DecisaoRevisao
    justificativa: str = Field(min_length=3, max_length=2000)

    @model_validator(mode="after")
    def _ajuste_coerente(self):
        self.justificativa = self.justificativa.strip()
        if len(self.justificativa) < 3:
            raise ValueError("Escreva a justificativa")
        if self.decisao == DecisaoRevisao.ajustar and self.vazio():
            raise ValueError("Para ajustar, informe nível, cenário, chuva ou bombas")
        if self.decisao != DecisaoRevisao.ajustar and not self.vazio():
            raise ValueError("Nível, cenário, chuva e bombas só valem para a decisão ajustar")
        return self


class RevisaoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    previsao_id: int
    decisao: DecisaoRevisao
    nivel_ajustado_m: Decimal | None
    cenario: str | None
    cenario_dique: CenarioDique | None
    justificativa: str
    revisor_nome: str
    revisada_em: datetime
    previsao_derivada_id: int | None
    diferencas: dict[str, Any] | None
    status_previsao: StatusPrevisao  # status da previsão depois da revisão
