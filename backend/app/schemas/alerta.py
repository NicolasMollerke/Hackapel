from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, computed_field, model_validator

from app.models.alerta import AlertaMicrorregiao, OrigemAlerta, TipoAlerta
from app.models.previsao import Acao

# Da mais grave para a menos grave.
ORDEM_GRAVIDADE = [Acao.evacuar, Acao.preparar_saida, Acao.atencao]


class AlertaMicrorregiaoSaida(BaseModel):
    """Uma microrregião coberta pelo alerta e a ação recomendada nela."""

    id: int
    codigo: str
    nome: str
    macrorregiao: str
    acao: Acao

    @model_validator(mode="before")
    @classmethod
    def _do_orm(cls, dado: Any) -> Any:
        if isinstance(dado, AlertaMicrorregiao):
            m = dado.microrregiao
            return {
                "id": m.id,
                "codigo": m.codigo,
                "nome": m.nome,
                "macrorregiao": m.macrorregiao,
                "acao": dado.acao,
            }
        return dado


class AlertaSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    previsao_id: int | None
    tipo: TipoAlerta
    titulo: str
    mensagem: str
    orientacoes: list[str]
    abrigo_indicado: str | None
    origem: OrigemAlerta
    publicado_em: datetime
    expira_em: datetime | None
    encerrado: bool
    microrregioes: list[AlertaMicrorregiaoSaida]

    @computed_field
    @property
    def acao_mais_grave(self) -> Acao | None:
        """A ação mais grave entre as microrregiões do alerta (null se não houver)."""
        acoes = {m.acao for m in self.microrregioes}
        return next((a for a in ORDEM_GRAVIDADE if a in acoes), None)
