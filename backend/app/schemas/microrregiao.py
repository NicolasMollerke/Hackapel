from pydantic import BaseModel, ConfigDict


class MicrorregiaoResumo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    codigo: str
    nome: str
    macrorregiao: str
