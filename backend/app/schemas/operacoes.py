from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

Tipo = Literal["socorro", "ilhadas", "alagamento", "bloqueio", "abrigo", "ajuda", "doacao", "relato"]
Prioridade = Literal["critica", "alta", "media", "baixa"]
Situacao = Literal["recebida", "em_atendimento", "atendida", "encerrada"]
SituacaoAbrigo = Literal["aberto", "preparando", "fechado"]


class _Saida(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class _Entrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class _Posicao(_Entrada):
    lat: float | None = Field(None, ge=-90, le=90)
    lon: float | None = Field(None, ge=-180, le=180)

    @model_validator(mode="after")
    def _par(self) -> Self:
        if (self.lat is None) != (self.lon is None):
            raise ValueError("Informe latitude e longitude juntas")
        return self


# ---- Ocorrências


class OcorrenciaEntrada(_Posicao):
    chave_cliente: str = Field(min_length=16, max_length=64, pattern=r"^[A-Za-z0-9-]+$")
    tipo: Tipo
    descricao: str | None = Field(None, max_length=2000)
    pessoas: int | None = Field(None, ge=1, le=500)
    contato: str | None = Field(None, max_length=120)
    endereco: str | None = Field(None, max_length=300)
    precisao_m: float | None = Field(None, ge=0, le=100_000)
    criada_em: AwareDatetime
    # Identificador anônimo, sorteado no app uma vez por instalação: agrupa os toques do mesmo aparelho.
    aparelho: str | None = Field(None, min_length=16, max_length=64, pattern=r"^[A-Za-z0-9-]+$")
    # "Ainda preciso de ajuda": o app manda a mesma chave com mais toques. Reenviar o mesmo número não soma.
    toques: int = Field(1, ge=1, le=1000)
    atualizada_em: AwareDatetime | None = None


class OcorrenciaPublica(_Saida):
    """O que o aparelho que enviou pode ler de volta. Sem texto, contato ou nome de agente."""

    chave_cliente: str
    protocolo: int
    situacao: Situacao
    recebida_em: datetime
    toques: int


class OcorrenciaSaida(_Saida):
    id: int
    origem: str
    tipo_original: Tipo
    tipo: Tipo
    descricao: str | None
    pessoas: int | None
    contato: str | None
    endereco: str | None
    lat: float | None
    lon: float | None
    precisao_m: float | None
    microrregiao_id: int | None
    criada_em: datetime
    recebida_em: datetime
    prioridade: Prioridade
    triagem: dict
    triagem_revisada: bool
    situacao: Situacao
    responsavel_id: int | None
    responsavel_nome: str | None
    duplicada_de_id: int | None
    desfecho: str | None
    encerrada_em: datetime | None
    versao: int
    ficticia: bool
    toques: int = 1
    ultima_em: datetime | None = None
    historico: list[dict] = []
    marcas: list[str] = []
    proximas: list[int] = []

    @field_validator("toques", mode="before")
    @classmethod
    def _toques(cls, v):
        return v or 1

    @field_validator("historico", "marcas", mode="before")
    @classmethod
    def _lista(cls, v):
        return v or []


class OcorrenciaMudanca(_Entrada):
    """`versao` é a que a pessoa estava vendo: se outra já mudou o registro, a API recusa."""

    versao: int
    tipo: Tipo | None = None
    prioridade: Prioridade | None = None
    situacao: Situacao | None = None
    responsavel_id: int | None = None
    duplicada_de_id: int | None = None
    motivo: str | None = Field(None, max_length=1000)
    confirmar_triagem: bool = False


# ---- Abrigos


Item = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class AbrigoEntrada(_Posicao):
    nome: str = Field(min_length=3, max_length=160)
    endereco: str = Field(min_length=3, max_length=300)
    situacao: SituacaoAbrigo = "preparando"
    capacidade: int = Field(ge=1, le=20000)
    acessivel: bool = False
    aceita_animais: bool = False
    recursos: list[Item] = Field(default=[], max_length=20)
    necessidades: list[Item] = Field(default=[], max_length=20)
    contato: str | None = Field(None, max_length=120)
    observacoes: str | None = Field(None, max_length=2000)


class AbrigoPublico(_Saida):
    id: int
    nome: str
    endereco: str
    lat: float | None
    lon: float | None
    capacidade: int
    vagas: int
    acessivel: bool
    aceita_animais: bool
    recursos: list[str]
    necessidades: list[str]
    ficticio: bool
    atualizado_em: datetime


class Exposicao(BaseModel):
    """A previsão em que o ponto do abrigo fica dentro da mancha."""

    cenario: str
    horizonte_horas: int
    acao: str


class AbrigoSaida(AbrigoPublico):
    situacao: SituacaoAbrigo
    ocupacao: int
    contato: str | None
    observacoes: str | None
    exposicao: list[Exposicao] | None  # None: sem coordenadas, não dá para avaliar


class OcupacaoEntrada(_Entrada):
    variacao: int = Field(ge=-5000, le=5000)
    motivo: str = Field(min_length=3, max_length=200)


class ItemEntrada(_Entrada):
    abrigo_id: int
    nome: str = Field(min_length=2, max_length=120)
    unidade: str = Field(min_length=1, max_length=20)
    minimo: float = Field(0, ge=0, le=1e8)


class ItemSaida(_Saida):
    id: int
    abrigo_id: int
    nome: str
    unidade: str
    quantidade: float
    minimo: float


class MovimentoEntrada(_Entrada):
    tipo: Literal["doacao", "saida", "transferencia"]
    quantidade: float = Field(gt=0, le=1e8)
    origem_destino: str | None = Field(None, max_length=200)
    destino_abrigo_id: int | None = None  # só na transferência


class MovimentoSaida(_Saida):
    id: int
    item_id: int
    tipo: str
    quantidade: float
    saldo: float
    origem_destino: str | None
    agente_nome: str
    quando: datetime


class VoluntarioEntrada(_Entrada):
    nome: str = Field(min_length=2, max_length=120)
    contato: str | None = Field(None, max_length=120)
    habilidades: list[Item] = Field(default=[], max_length=20)
    dirige: bool = False
    disponivel: bool = True
    abrigo_id: int | None = None


class VoluntarioSaida(_Saida):
    id: int
    nome: str
    contato: str | None
    habilidades: list[str]
    dirige: bool
    disponivel: bool
    abrigo_id: int | None
    ficticio: bool


class TransporteEntrada(_Entrada):
    origem: str = Field(min_length=3, max_length=300)
    abrigo_id: int
    ocorrencia_id: int | None = None
    pessoas: int = Field(ge=1, le=200)
    precisa_acessivel: bool = False
    com_animais: bool = False


class TransporteMudanca(_Entrada):
    situacao: Literal["designado", "em_rota", "concluido", "cancelado"]
    voluntario_id: int | None = None


class TransporteSaida(_Saida):
    id: int
    origem: str
    abrigo_id: int
    ocorrencia_id: int | None
    pessoas: int
    precisa_acessivel: bool
    com_animais: bool
    situacao: str
    voluntario_id: int | None
    ficticio: bool
    criado_em: datetime
    atualizado_em: datetime


class ResumoOperacoes(BaseModel):
    sos_abertos: int
    sos_sem_responsavel: int
    ocorrencias_abertas: int
    abrigos_abertos: int
    vagas: int
    capacidade: int
    transportes_ativos: int
    itens_abaixo_do_minimo: int


# ---- Sistema


class EventoSaida(_Saida):
    id: int
    quando: datetime
    agente_nome: str
    acao: str
    entidade: str
    entidade_id: str | None
    detalhes: dict | None


class AgenteEntrada(_Entrada):
    usuario: str = Field(min_length=3, max_length=60, pattern=r"^[a-z0-9._-]+$")
    nome: str = Field(min_length=2, max_length=120)
    perfil: Literal["consulta", "revisao", "publicacao", "administracao"]
    senha: str = Field(min_length=8, max_length=200)


class AgenteMudanca(_Entrada):
    nome: str | None = Field(None, min_length=2, max_length=120)
    perfil: Literal["consulta", "revisao", "publicacao", "administracao"] | None = None
    ativo: bool | None = None
    senha: str | None = Field(None, min_length=8, max_length=200)


class AgenteLista(_Saida):
    id: int
    usuario: str
    nome: str
    perfil: str
    ativo: bool
    criado_em: datetime


class ConfiguracaoSaida(BaseModel):
    chave: str
    valor: int
    padrao: int
    minimo: int
    maximo: int
    unidade: str
    rotulo: str
    alterada_por: str | None = None
    alterada_em: datetime | None = None


class ConfiguracaoEntrada(_Entrada):
    valor: int
