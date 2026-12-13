from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.previsao import Acao, CenarioDique, OrigemPrevisao, StatusPrevisao


class AreaEntrada(BaseModel):
    acao: Acao
    geometria: dict[str, Any]  # GeoJSON do tipo Polygon ou MultiPolygon


class PrevisaoEntrada(BaseModel):
    horizonte_horas: int = Field(gt=0, le=240)
    nivel_canal_m: Decimal = Field(gt=0, lt=10)
    nivel_min_m: Decimal | None = None
    nivel_max_m: Decimal | None = None
    cenario_dique: CenarioDique
    domicilios_atingidos: int | None = None
    entradas: dict[str, Any] = {}
    areas: list[AreaEntrada] = []


class AreaResumo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    acao: Acao


class PrevisaoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    criada_em: datetime
    horizonte_horas: int
    nivel_canal_m: Decimal | None
    nivel_min_m: Decimal | None
    nivel_max_m: Decimal | None
    cenario: str | None = None  # A a G; cenario_dique é o nome antigo de A e D
    cenario_dique: CenarioDique | None
    domicilios_atingidos: int | None
    domicilios_p05: int | None = None
    domicilios_p95: int | None = None
    domicilios_esperado: Decimal | None = None  # média (domicilios_atingidos é a mediana)
    tipo_impacto: str | None = None
    referencia: str | None = None
    emitida_em: datetime | None = None
    alvo_em: datetime | None = None
    entradas: dict[str, Any]
    status: StatusPrevisao
    previsao_origem_id: int | None
    origem: OrigemPrevisao
    execucao_id: int | None
    horizonte_dias: int | None
    simulacao: bool
    # No MARÉ as áreas vêm das manchas reaproveitáveis; a resposta tem o mesmo formato.
    areas: list[AreaResumo] = Field(validation_alias="areas_resumidas")
