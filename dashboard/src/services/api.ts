import type { FeatureCollection, MultiPolygon, Polygon } from 'geojson';

/*
 * Chamadas ao backend (FastAPI). Os tipos seguem os schemas de backend/app/schemas/.
 * Campos Decimal do Pydantic chegam como texto ("2.35"); os float, como número.
 */

export const API_URL = (import.meta.env.VITE_API_URL ?? 'http://localhost:8000').replace(/\/$/, '');

export type Cenario = 'resiste' | 'falha';
export type StatusPrevisao = 'pendente' | 'aprovada' | 'ajustada' | 'rejeitada';
export type StatusExecucao = 'sucesso' | 'erro';
export type Acao = 'atencao' | 'preparar_saida' | 'evacuar';
export type NivelTempo = 'verde' | 'amarelo' | 'laranja' | 'vermelho';
export type Decisao = 'aprovar' | 'ajustar' | 'rejeitar';
export type Decimal = string;

// ---- GET /painel/resumo (app/schemas/painel.py: PainelResumo)
export type PorCenario = { resiste: number | null; falha: number | null };
export type Faixa = { min: number | null; max: number | null };
export type PrevisaoCurta = { id: number; status: StatusPrevisao };

export type HorizonteResumo = {
  horizonte_dias: number;
  nivel_min_m: number;
  nivel_central_m: number;
  nivel_max_m: number;
  domicilios_central: PorCenario;
  domicilios_faixa: { resiste: Faixa; falha: Faixa };
  previsoes: { resiste: PrevisaoCurta | null; falha: PrevisaoCurta | null };
};

export type PainelResumo = {
  regua: { valor_m: Decimal; medido_em: string | null; fonte: string | null; origem: 'leitura' | 'execucao' };
  execucao: {
    id: number;
    iniciada_em: string;
    finalizada_em: string | null;
    status: StatusExecucao;
    mensagem: string | null;
    versao_modelo: string | null;
  };
  dados_execucao_id: number;
  versao_modelo: string | null;
  gerado_em: string | null;
  previsao_tempo_baixada_em: string | null;
  domicilios_hoje: PorCenario;
  horizontes: HorizonteResumo[];
  referencia_2024: { regua_m: number; domicilios: number };
  pendentes: number;
  saturacao: {
    chuva_7d_mm: number | null;
    chuva_30d_mm: number | null;
    chuva_60d_mm: number | null;
    alerta: boolean | null;
    regra: string | null;
    erro: string | null;
  };
  aviso_dique: {
    ativo: boolean;
    horizonte_dias: number | null;
    domicilios_resiste: number | null;
    domicilios_falha: number | null;
    criterio: string;
    nota_modelo: string | null;
  };
};

// ---- Leituras (app/schemas/leitura.py: LeituraSaida; app/schemas/mare.py: ReguaEntrada)
export type Leitura = {
  id: number;
  estacao: string;
  nivel_m: Decimal;
  medido_em: string;
  fonte: string;
  observacao: string | null;
};

export type ReguaEntrada = {
  nivel_m: number;
  fonte: string;
  medido_em?: string;
  observacao?: string;
};

// ---- Previsões (app/schemas/previsao.py: PrevisaoSaida; app/schemas/painel.py: PrevisaoAtual)
export type Execucao = {
  id: number;
  iniciada_em: string;
  finalizada_em: string | null;
  versao_modelo: string | null;
  regua_m: Decimal;
  fonte_regua: string | null;
  status: StatusExecucao;
  mensagem: string | null;
  previsao_tempo_baixada_em: string | null;
};

/** O que o importar_motor grava em previsoes.entradas (modelo MARÉ). */
export type EntradasMare = {
  regua_m?: number;
  fonte_regua?: string | null;
  versao_modelo?: string;
  gerado_em?: string;
  saturacao_chuva?: {
    chuva_7d_mm?: number;
    chuva_30d_mm?: number;
    chuva_60d_mm?: number;
    alerta?: boolean;
    regra?: string;
    erro?: string;
  } | null;
  cenario_modelo?: string;
  nivel_mancha_m?: number;
  domicilios_faixa?: Faixa;
};

export type Previsao = {
  id: number;
  criada_em: string;
  horizonte_horas: number;
  nivel_canal_m: Decimal | null;
  nivel_min_m: Decimal | null;
  nivel_max_m: Decimal | null;
  cenario_dique: Cenario;
  domicilios_atingidos: number | null;
  entradas: EntradasMare;
  status: StatusPrevisao;
  previsao_origem_id: number | null;
  origem: 'cenario_cotas' | 'modelo_mare';
  execucao_id: number | null;
  horizonte_dias: number | null;
  simulacao: boolean;
  areas: { id: number; acao: Acao }[];
};

export type PrevisaoAtual = {
  previsao: Previsao;
  validada: boolean;
  execucao: Execucao;
  domicilios: PorCenario;
  cenarios: { id: number; cenario_dique: Cenario; status: StatusPrevisao; domicilios_atingidos: number | null }[];
};

export type ImpactoBairro = { bairro: string; domicilios: number; prof_media_m: Decimal | null };

export type AreasGeoJSON = FeatureCollection<
  Polygon | MultiPolygon,
  { area_id: number; previsao_id: number; acao: Acao }
>;

// ---- Revisão (app/schemas/revisao.py)
export type RevisaoEntrada = {
  decisao: Decisao;
  justificativa: string;
  revisor_nome: string;
  nivel_ajustado_m?: number;
  cenario_dique?: Cenario;
};

export type RevisaoSaida = {
  id: number;
  previsao_id: number;
  decisao: Decisao;
  nivel_ajustado_m: Decimal | null;
  cenario_dique: Cenario | null;
  justificativa: string;
  revisor_nome: string;
  revisada_em: string;
  status_previsao: StatusPrevisao;
};

// ---- Tempo (app/schemas/painel.py: DiaTempo; app/schemas/mare.py: AlertaTempoSaida)
export type DiaTempo = {
  dia: string;
  chuva_mm: number | null;
  chuva_max_1h_mm: number | null;
  rajada_kmh: number | null;
  temp_max_c: number | null;
  temp_min_c: number | null;
  prob_trovoada: number | null;
  pior_nivel: NivelTempo | null;
};

export type AlertaTempo = {
  dia: string;
  ameaca: string;
  nivel: NivelTempo;
  valor: Decimal | null;
  detalhe: string | null;
};

// ---- Avisos publicados (app/schemas/alerta.py: AlertaSaida, AlertaEntrada, AreaSugerida)
export type TipoAlerta = 'evacuacao' | 'alerta_cheia' | 'interdicao_via' | 'abrigo_aberto' | 'informativo';
export type OrigemAlerta = 'defesa_civil' | 'previsao_aprovada' | 'demonstracao';

export type Microrregiao = { id: number; codigo: string; nome: string; macrorregiao: string };

export type Aviso = {
  id: number;
  previsao_id: number | null;
  tipo: TipoAlerta;
  titulo: string;
  mensagem: string;
  orientacoes: string[];
  abrigo_indicado: string | null;
  origem: OrigemAlerta;
  publicado_em: string;
  expira_em: string | null;
  encerrado: boolean;
  microrregioes: (Microrregiao & { acao: Acao })[];
  acao_mais_grave: Acao | null;
};

export type AvisoEntrada = {
  titulo: string;
  mensagem: string;
  orientacoes: string[];
  acao: Acao;
  microrregiao_ids: number[];
  /** null: fica em vigor até ser encerrado no painel. */
  vigencia_horas: number | null;
  previsao_id?: number;
};

export type AreaSugerida = Microrregiao & { acao: Acao; area_atingida_m2: number };

// ---------------------------------------------------------------------------------

/** Erro de uma chamada: status HTTP (0 = sem conexão) e a mensagem do backend. */
export class ErroApi extends Error {
  readonly status: number;

  constructor(status: number, mensagem: string) {
    super(mensagem);
    this.name = 'ErroApi';
    this.status = status;
  }
}

function mensagemDoErro(corpo: unknown, status: number): string {
  const detalhe = (corpo as { detail?: unknown } | null)?.detail;
  if (typeof detalhe === 'string') return detalhe;
  if (Array.isArray(detalhe)) {
    return detalhe.map((d) => (d as { msg?: string }).msg ?? '').filter(Boolean).join('; ');
  }
  return `Erro ${status}`;
}

async function pedir<T>(caminho: string, init?: RequestInit): Promise<T> {
  let resposta: Response;
  try {
    resposta = await fetch(`${API_URL}${caminho}`, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init?.headers },
    });
  } catch {
    throw new ErroApi(0, 'Sem conexão com o servidor');
  }
  const corpo: unknown = await resposta.json().catch(() => null);
  if (!resposta.ok) throw new ErroApi(resposta.status, mensagemDoErro(corpo, resposta.status));
  return corpo as T;
}

export const getPainelResumo = () => pedir<PainelResumo>('/painel/resumo');

export const getHistoricoRegua = (dias = 30) => pedir<Leitura[]>(`/regua/historico?dias=${dias}`);

export const informarRegua = (entrada: ReguaEntrada) =>
  pedir<Leitura>('/regua', { method: 'POST', body: JSON.stringify(entrada) });

export const getPrevisaoAtual = (cenario: Cenario = 'resiste', horizonteDias = 0) =>
  pedir<PrevisaoAtual>(`/previsoes/atual?cenario_dique=${cenario}&horizonte_dias=${horizonteDias}`);

export const getPrevisao = (id: number) => pedir<Previsao>(`/previsoes/${id}`);

export const getAreasPrevisao = (id: number) => pedir<AreasGeoJSON>(`/previsoes/${id}/areas`);

export const getImpactosBairro = (id: number) => pedir<ImpactoBairro[]>(`/previsoes/${id}/impactos-bairro`);

export const revisarPrevisao = (id: number, entrada: RevisaoEntrada) =>
  pedir<RevisaoSaida>(`/previsoes/${id}/revisao`, { method: 'POST', body: JSON.stringify(entrada) });

export const getPrevisaoTempo = (dias = 7) => pedir<DiaTempo[]>(`/tempo/previsao?dias=${dias}`);

export const getAlertasTempo = (dias = 7) => pedir<AlertaTempo[]>(`/tempo/alertas?dias=${dias}`);

export const getAvisos = () => pedir<Aviso[]>('/alertas');

export const emitirAviso = (entrada: AvisoEntrada) =>
  pedir<Aviso>('/alertas', { method: 'POST', body: JSON.stringify(entrada) });

export const encerrarAviso = (id: number) => pedir<Aviso>(`/alertas/${id}/encerrar`, { method: 'POST' });

export const getMicrorregioes = () => pedir<Microrregiao[]>('/microrregioes');

export const getAreasSugeridas = (previsaoId: number) =>
  pedir<AreaSugerida[]>(`/alertas/areas-sugeridas?previsao_id=${previsaoId}`);
