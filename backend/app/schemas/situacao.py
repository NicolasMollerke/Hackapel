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
    fonte: str | None = None
    # Réguas do nível atual e do previsto: só dá para comparar se forem a mesma.
    referencia_atual: str | None = None
    referencia_previsto: str | None = None
    alvo_em: datetime | None = None
    publicacao_id: int | None = None


class SituacaoSaida(BaseModel):
    microrregiao: MicrorregiaoSituacao | None
    acao: Acao | None
    alerta_id: int | None
    canal: CanalSituacao
