import type { FeatureCollection } from 'geojson';

export type PredictionStatus = 'pendente' | 'aprovada' | 'ajustada' | 'rejeitada';
export type Decision = 'aprovar' | 'ajustar' | 'rejeitar';

export type Prediction = {
  id: number;
  created_at: string;
  horizon_hours: number;
  predicted_level_m: number;
  status: PredictionStatus;
  affected_residences: number | null;
  inputs: {
    rain_mm_24h?: number;
    laguna_level_m?: number;
    wind?: string;
  };
  flood_area?: FeatureCollection | null;
};

export type ReviewInput = {
  decision: Decision;
  justification: string;
  adjusted_level_m?: number;
};

export const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  });
  if (!res.ok) {
    throw new Error(`Erro ${res.status} em ${path}`);
  }
  return (await res.json()) as T;
}

export function getPredictions() {
  return request<Prediction[]>('/predictions');
}

export function reviewPrediction(id: number, review: ReviewInput) {
  return request<Prediction>(`/predictions/${id}/review`, {
    method: 'POST',
    body: JSON.stringify(review),
  });
}
