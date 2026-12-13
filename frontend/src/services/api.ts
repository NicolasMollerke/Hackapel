import type { Feature, FeatureCollection, MultiPolygon, Polygon } from 'geojson';

import { unicoEmCurso } from '@/lib/atualizacao';

// URL do backend, definida em frontend/.env (EXPO_PUBLIC_API_URL).
// No celular, use o IP do computador, nunca "localhost".
const API_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000';

const TIMEOUT_MS = 8000;

/** Resposta do servidor com status de erro (4xx/5xx). Sem conexão, o fetch lança outro erro. */
export class ErroHttp extends Error {
  readonly status: number;
  /** Corpo da resposta, se for JSON (um 429 do SOS traz o recibo: o pedido foi gravado). */
  readonly corpo: unknown;
  /** Retry-After em segundos, se o servidor mandou. */
  readonly esperaS: number | null;

  constructor(status: number, path: string, corpo: unknown = null, esperaS: number | null = null) {
    super(`Erro ${status} em ${path}`);
    this.name = 'ErroHttp';
    this.status = status;
    this.corpo = corpo;
    this.esperaS = esperaS;
  }
}

const unico = unicoEmCurso();

/** Consultas (GET) iguais em curso viram uma só; envios seguem um por um, pela fila. */
function request<T>(path: string, init?: RequestInit): Promise<T> {
  return init?.method && init.method !== 'GET' ? pedir<T>(path, init) : unico(path, () => pedir<T>(path, init));
}

async function pedir<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);

  try {
    const res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init?.headers },
      signal: controller.signal,
    });
    if (!res.ok) {
      const espera = Number(res.headers.get('Retry-After'));
      const corpo = await res.json().catch(() => null);
      throw new ErroHttp(res.status, path, corpo, Number.isFinite(espera) && espera > 0 ? espera : null);
    }
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

// ---- Mapa publicado (backend/app/routes/publico.py) ----

export type Acao = 'evacuar' | 'preparar_saida' | 'atencao';

/** Campos Decimal do backend chegam como string no JSON (ex.: "2.60"). */
type Decimal = string | number;

/** O que a Defesa Civil liberou para a população. Previsões em análise nunca chegam ao app. */
export type PublicacaoMapa = {
  id: number;
  previsao_id: number;
  versao_modelo: string | null;
  cenario: string; // A a F
  nome_cenario: string;
  horizonte_horas: number;
  emitida_em: string | null;
  alvo_em: string | null;
  referencia: string | null;
  nivel_m: Decimal | null;
  nivel_min_m: Decimal | null;
  nivel_max_m: Decimal | null;
  domicilios: number | null;
  publicada_em: string;
  valida_ate: string;
};

export type AreaProps = { area_id: number; previsao_id: number; acao: Acao };
export type AreaFeature = Feature<Polygon | MultiPolygon, AreaProps>;
export type AreasGeoJSON = FeatureCollection<Polygon | MultiPolygon, AreaProps>;

/** "sem_publicacao" é uma resposta do servidor: diferente de erro e de falta de conexão. */
export type MapaPublico = {
  estado: 'vigente' | 'sem_publicacao';
  motivo: 'nenhuma' | 'expirada' | 'retirada' | null;
  consultado_em: string;
  publicacao: PublicacaoMapa | null;
  areas: AreasGeoJSON | null;
};

/** GET /publico/mapa — a publicação em vigor, com as áreas na mesma resposta. */
export function buscarMapaPublico() {
  return request<MapaPublico>('/publico/mapa');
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
    /** Régua de cada nível: só dá para comparar se forem a mesma. */
    referencia_atual: string | null;
    referencia_previsto: string | null;
    alvo_em: string | null;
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

// ---- Pedidos, relatos e abrigos (backend/app/routes/operacoes.py) ----

export type TipoOcorrencia =
  | 'socorro'
  | 'ilhadas'
  | 'alagamento'
  | 'bloqueio'
  | 'abrigo'
  | 'ajuda'
  | 'doacao'
  | 'relato';

export type OcorrenciaEnvio = {
  chave_cliente: string;
  tipo: TipoOcorrencia;
  descricao?: string;
  pessoas?: number;
  contato?: string;
  endereco?: string;
  lat?: number;
  lon?: number;
  criada_em: string;
  /** Identificador anônimo do aparelho, sorteado no app: agrupa os toques de SOS. */
  aparelho?: string;
  /** Toques no mesmo pedido ("Ainda preciso de ajuda"). */
  toques?: number;
  atualizada_em?: string;
};

export type ReciboOcorrencia = {
  chave_cliente: string;
  protocolo: number;
  situacao: 'recebida' | 'em_atendimento' | 'atendida' | 'encerrada';
  recebida_em: string;
  /** Toques que o servidor registrou no pedido. */
  toques?: number;
};

/** POST /publico/ocorrencias — reenviar a mesma chave devolve o mesmo registro. */
export function enviarOcorrencia(envio: OcorrenciaEnvio) {
  return request<ReciboOcorrencia>('/publico/ocorrencias', { method: 'POST', body: JSON.stringify(envio) });
}

export function acompanharOcorrencia(chave: string) {
  return request<ReciboOcorrencia>(`/publico/ocorrencias/${encodeURIComponent(chave)}`);
}

export type AbrigoPublico = {
  id: number;
  nome: string;
  endereco: string;
  lat: number | null;
  lon: number | null;
  capacidade: number;
  vagas: number;
  acessivel: boolean;
  aceita_animais: boolean;
  recursos: string[];
  necessidades: string[];
  /** Cadastro inventado para a demonstração. */
  ficticio: boolean;
  atualizado_em: string;
};

/** GET /publico/abrigos — só os abertos. */
export function listarAbrigos() {
  return request<AbrigoPublico[]>('/publico/abrigos');
}

export { API_URL };
