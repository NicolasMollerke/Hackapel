import type { Feature, FeatureCollection, MultiPolygon, Polygon } from 'geojson';

// URL do backend, definida em frontend/.env (EXPO_PUBLIC_API_URL).
// No celular, use o IP do computador, nunca "localhost".
const API_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000';

const TIMEOUT_MS = 8000;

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
      throw new Error(`Erro ${res.status} em ${path}`);
    }
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

export function getHealth() {
  return request<{ status: string }>('/health');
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

/** GET /previsoes/{id}/areas — áreas da previsão em GeoJSON. */
export function buscarAreasDaPrevisao(previsaoId: number) {
  return request<AreasGeoJSON>(`/previsoes/${previsaoId}/areas`);
}

export { API_URL };
