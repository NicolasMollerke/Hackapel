from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel

from app.models.previsao import Acao


class MicrorregiaoSituacao(BaseModel):
    id: int
    nome: str
    macrorregiao: str


class CanalSituacao(BaseModel):
    nivel_atual_m: Decimal | None
    medido_em: datetime | None
    nivel_previsto_m: Decimal | None
    horizonte_horas: int | None
    cota_atencao_m: Decimal | None


class SituacaoSaida(BaseModel):
    microrregiao: MicrorregiaoSituacao | None
    acao: Acao | None
    alerta_id: int | None
    canal: CanalSituacao
