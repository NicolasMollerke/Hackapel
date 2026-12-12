from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.previsao import CenarioDique, StatusPrevisao
from app.models.revisao import DecisaoRevisao


class RevisaoEntrada(BaseModel):
    decisao: DecisaoRevisao
    justificativa: str = Field(min_length=3, max_length=2000)
    revisor_nome: str = Field(min_length=2, max_length=120)
    # Só em "ajustar" (pelo menos um dos dois).
    nivel_ajustado_m: Decimal | None = Field(None, gt=0, lt=10, max_digits=4, decimal_places=2)
    cenario_dique: CenarioDique | None = None

    @model_validator(mode="after")
    def _ajuste_coerente(self):
        ajuste = self.nivel_ajustado_m is not None or self.cenario_dique is not None
        if self.decisao == DecisaoRevisao.ajustar and not ajuste:
            raise ValueError("Para ajustar, informe nivel_ajustado_m e/ou cenario_dique")
        if self.decisao != DecisaoRevisao.ajustar and ajuste:
            raise ValueError("nivel_ajustado_m e cenario_dique só valem para a decisão ajustar")
        self.justificativa = self.justificativa.strip()
        self.revisor_nome = self.revisor_nome.strip()
        return self


class RevisaoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    previsao_id: int
    decisao: DecisaoRevisao
    nivel_ajustado_m: Decimal | None
    cenario_dique: CenarioDique | None
    justificativa: str
    revisor_nome: str
    revisada_em: datetime
    status_previsao: StatusPrevisao  # status da previsão depois da revisão
