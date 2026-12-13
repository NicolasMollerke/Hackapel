import type { Feature, FeatureCollection, MultiPolygon, Polygon } from 'geojson';

// URL do backend, definida em frontend/.env (EXPO_PUBLIC_API_URL).
// No celular, use o IP do computador, nunca "localhost".
const API_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000';

const TIMEOUT_MS = 8000;

/** Resposta do servidor com status de erro (4xx/5xx). Sem conexão, o fetch lança outro erro. */
export class ErroHttp extends Error {
  readonly status: number;

  constructor(status: number, path: string) {
    super(`Erro ${status} em ${path}`);
    this.name = 'ErroHttp';
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);

  try {
    const res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init?.headers },
      signal: controller.signal,
    });
    if (!res.ok) {
      throw new ErroHttp(res.status, path);
    }
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

// ---- Previsões (backend/app/routes/previsoes.py) ----

export type Acao = 'evacuar' | 'preparar_saida' | 'atencao';
export type StatusPrevisao = 'pendente' | 'aprovada' | 'ajustada' | 'rejeitada';

/** Campos Decimal do backend chegam como string no JSON (ex.: "2.60"). */
type Decimal = string | number;

export type Previsao = {
  id: number;
  criada_em: string;
  horizonte_horas: number;
  nivel_canal_m: Decimal;
  nivel_min_m: Decimal | null;
  nivel_max_m: Decimal | null;
  cenario_dique: 'resiste' | 'falha';
  domicilios_atingidos: number | null;
  status: StatusPrevisao;
  previsao_origem_id: number | null;
  areas: { id: number; acao: Acao }[];
};

export type AreaProps = { area_id: number; previsao_id: number; acao: Acao };
export type AreaFeature = Feature<Polygon | MultiPolygon, AreaProps>;
export type AreasGeoJSON = FeatureCollection<Polygon | MultiPolygon, AreaProps>;

/** GET /previsoes — da mais recente para a mais antiga. */
export function listarPrevisoes(status?: StatusPrevisao) {
  const query = status ? `?status=${status}` : '';
  return request<Previsao[]>(`/previsoes${query}`);
}

export type PrevisaoAtual = {
  previsao: Previsao;
  /** true quando esta previsão foi aprovada ou ajustada pela Defesa Civil. */
  validada: boolean;
};

/**
 * GET /previsoes/atual — previsão do modelo exibido (MARÉ v2) para o cenário e horizonte
 * pedidos: a da rodada mais recente com previsão validada; se não houver, a mais recente.
 */
export function buscarPrevisaoAtual(cenario: 'resiste' | 'falha' = 'resiste', horizonteDias = 0) {
  return request<PrevisaoAtual>(`/previsoes/atual?cenario_dique=${cenario}&horizonte_dias=${horizonteDias}`);
}

/** GET /previsoes/{id}/areas — áreas da previsão em GeoJSON. */
export function buscarAreasDaPrevisao(previsaoId: number) {
  return request<AreasGeoJSON>(`/previsoes/${previsaoId}/areas`);
}

// ---- Alertas e situação (backend/app/routes/alertas.py e situacao.py) ----

export type TipoAlerta =
  | 'evacuacao'
  | 'alerta_cheia'
  | 'interdicao_via'
  | 'abrigo_aberto'
  | 'informativo';
export type OrigemAlerta = 'defesa_civil' | 'previsao_aprovada' | 'demonstracao';

export type AlertaMicrorregiao = {
  id: number;
  codigo: string;
  nome: string;
  macrorregiao: string;
  acao: Acao;
};

export type Alerta = {
  id: number;
  previsao_id: number | null;
  tipo: TipoAlerta;
  titulo: string;
  mensagem: string;
  /** Lista "o que fazer". */
  orientacoes: string[];
  abrigo_indicado: string | null;
  origem: OrigemAlerta;
  publicado_em: string;
  expira_em: string | null;
  encerrado: boolean;
  microrregioes: AlertaMicrorregiao[];
  acao_mais_grave: Acao | null;
};

export type Situacao = {
  microrregiao: { id: number; nome: string; macrorregiao: string } | null;
  acao: Acao | null;
  alerta_id: number | null;
  canal: {
    nivel_atual_m: Decimal | null;
    medido_em: string | null;
    nivel_previsto_m: Decimal | null;
    horizonte_horas: number | null;
    /** null quando a cota não está configurada no backend: o app esconde a linha. */
    cota_atencao_m: Decimal | null;
  };
};

/** GET /alertas — do mais grave para o menos grave, depois do mais recente. */
export function listarAlertas(filtro: { emVigor?: boolean; microrregiaoId?: number } = {}) {
  const params = new URLSearchParams();
  if (filtro.emVigor !== undefined) params.set('em_vigor', String(filtro.emVigor));
  if (filtro.microrregiaoId !== undefined) params.set('microrregiao_id', String(filtro.microrregiaoId));
  const query = params.toString();
  return request<Alerta[]>(`/alertas${query ? `?${query}` : ''}`);
}

/** GET /situacao — sem posição, devolve só o nível do canal. */
export function buscarSituacao(posicao?: { latitude: number; longitude: number } | null) {
  const query = posicao ? `?lat=${posicao.latitude}&lon=${posicao.longitude}` : '';
  return request<Situacao>(`/situacao${query}`);
}

export { API_URL };
