from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, computed_field, field_validator, model_validator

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


class AlertaCentral(AlertaSaida):
    """Visão interna: inclui rascunhos, autoria e o resultado do envio."""

    rascunho: bool
    autor_nome: str | None
    justificativa: str | None
    encerrado_em: datetime | None
    encerrado_por: str | None
    envio: dict[str, Any] | None


class ConfirmarPublicacao(BaseModel):
    confirmar: Literal[True]


class AlertaEntrada(BaseModel):
    """Rascunho de alerta preparado no painel (POST /alertas). Só sai com /alertas/{id}/publicar.

    O nível vale para todas as microrregiões escolhidas. Sem vigência (null), o alerta fica
    em vigor até ser encerrado no painel.
    """

    titulo: str = Field(min_length=1, max_length=200)
    mensagem: str = Field(min_length=1, max_length=2000)
    orientacoes: list[Annotated[str, StringConstraints(max_length=300)]] = Field(default_factory=list, max_length=10)
    acao: Acao
    microrregiao_ids: list[int] = Field(min_length=1, max_length=200)
    vigencia_horas: int | None = Field(default=24, ge=1, le=168)
    # Previsão que embasou o alerta: só aprovadas. Sem ela o aviso é manual e exige justificativa.
    previsao_id: int | None = None
    justificativa: str | None = Field(None, max_length=2000)

    @field_validator("titulo", "mensagem")
    @classmethod
    def _nao_vazio(cls, valor: str) -> str:
        valor = valor.strip()
        if not valor:
            raise ValueError("não pode ficar em branco")
        return valor

    @field_validator("orientacoes")
    @classmethod
    def _limpar_orientacoes(cls, valor: list[str]) -> list[str]:
        return [o.strip() for o in valor if o.strip()]

    @model_validator(mode="after")
    def _manual_com_justificativa(self):
        self.justificativa = (self.justificativa or "").strip() or None
        if self.previsao_id is None and self.justificativa is None:
            raise ValueError("Aviso sem previsão aprovada precisa de justificativa")
        return self

    @field_validator("microrregiao_ids")
    @classmethod
    def _sem_repetidos(cls, valor: list[int]) -> list[int]:
        return list(dict.fromkeys(valor))


class AreaSugerida(BaseModel):
    """Microrregião atingida pela mancha de uma previsão (GET /alertas/areas-sugeridas)."""

    id: int
    codigo: str
    nome: str
    macrorregiao: str
    acao: Acao  # a mais grave entre as manchas que tocam a microrregião
    area_atingida_m2: int
