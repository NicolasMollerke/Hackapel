"""O que a população recebe. Nada de justificativa, nome de agente ou previsão não publicada."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel


class PublicacaoPublica(BaseModel):
    id: int
    previsao_id: int
    versao_modelo: str | None
    cenario: str
    nome_cenario: str
    horizonte_horas: int
    emitida_em: datetime | None
    alvo_em: datetime | None
    referencia: str | None
    nivel_m: Decimal | None
    nivel_min_m: Decimal | None
    nivel_max_m: Decimal | None
    domicilios: int | None
    publicada_em: datetime
    valida_ate: datetime


class MapaPublico(BaseModel):
    """Sempre 200: "sem publicação" é uma resposta do servidor, diferente de erro ou falta de conexão."""

    estado: Literal["vigente", "sem_publicacao"]
    motivo: Literal["nenhuma", "expirada", "retirada"] | None = None
    consultado_em: datetime
    publicacao: PublicacaoPublica | None = None
    areas: dict[str, Any] | None = None  # GeoJSON na mesma resposta: mapa e dados nunca se separam
