from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TarefaEntrada(BaseModel):
    tipo: Literal["rodada", "aprendizado", "candidato"]


class TarefaSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tipo: str
    situacao: str
    passo: int
    passos: int
    descricao: str
    tentativa: int
    mensagem: str | None
    pedida_por: str
    iniciada_em: datetime
    atualizada_em: datetime
    finalizada_em: datetime | None


class EstadoTarefas(BaseModel):
    ligado: bool
    tarefa: TarefaSaida | None
    estimativas_s: dict[str, int] = {}


class TrocaEntrada(BaseModel):
    motivo: str = Field(min_length=3, max_length=500, pattern=r"\S")


class Novidades(BaseModel):
    """O que a central compara para saber se algo mudou. Barato: pode ser pedido a cada minuto."""

    execucao_id: int | None
    execucao_em: datetime | None
    evento_id: int
    tarefa: TarefaSaida | None
