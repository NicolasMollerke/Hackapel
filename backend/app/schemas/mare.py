from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.execucao import StatusExecucao
from app.models.leitura import Referencia
from app.models.mare import NivelAlertaTempo


class ExecucaoSaida(BaseModel):
    """Execução do modelo sem o painel completo (ele vem em GET /execucoes/{id}/painel)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    iniciada_em: datetime
    finalizada_em: datetime | None
    versao_modelo: str | None
    regua_m: Decimal | None  # nula se a tentativa falhou antes de saber o nível
    referencia: str | None = None
    regua_medida_em: datetime | None = None
    etapa_erro: str | None = None
    fonte_regua: str | None
    status: StatusExecucao
    mensagem: str | None
    previsao_tempo_baixada_em: datetime | None


class ImpactoBairroSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    bairro: str
    domicilios: int
    prof_media_m: Decimal | None


class AlertaTempoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    dia: date
    ameaca: str
    nivel: NivelAlertaTempo
    valor: Decimal | None
    detalhe: str | None


class ReguaEntrada(BaseModel):
    """Leitura da régua do Canal São Gonçalo informada pela Defesa Civil."""

    nivel_m: Decimal = Field(gt=0, lt=10, max_digits=4, decimal_places=3)
    referencia: Referencia  # em qual régua: cada uma tem seu zero
    fonte: str = Field(min_length=1, max_length=120)
    medido_em: datetime | None = None  # padrão: agora
    observacao: str | None = Field(None, max_length=500)

    @field_validator("medido_em")
    @classmethod
    def _horario_valido(cls, valor: datetime | None) -> datetime | None:
        if valor is None:
            return None
        if valor.tzinfo is None:
            raise ValueError("informe o fuso do horário")
        if valor > datetime.now(timezone.utc) + timedelta(minutes=10):
            raise ValueError("o horário da medição está no futuro")
        return valor
