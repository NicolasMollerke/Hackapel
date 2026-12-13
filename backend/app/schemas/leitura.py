from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.models.leitura import EstacaoNivel


class LeituraSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    estacao: EstacaoNivel
    nivel_m: Decimal
    medido_em: datetime
    fonte: str
    observacao: str | None = None
    unidade: str = "m"
    referencia: str | None = None  # régua; nula = não informada (não se presume)
    recebida_em: datetime | None = None
    qualidade: str | None = None
