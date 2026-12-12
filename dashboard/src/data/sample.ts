import type { Prediction } from '../services/api';

// Dados de exemplo, usados só enquanto o backend não tem a rota /predictions.
export const SAMPLE_PREDICTIONS: Prediction[] = [
  {
    id: 3,
    created_at: '2026-12-12T09:00:00-03:00',
    horizon_hours: 48,
    predicted_level_m: 2.6,
    status: 'pendente',
    affected_residences: null,
    inputs: { rain_mm_24h: 85, laguna_level_m: 2.1, wind: 'Sul, 40 km/h' },
  },
  {
    id: 2,
    created_at: '2026-12-11T15:00:00-03:00',
    horizon_hours: 24,
    predicted_level_m: 1.8,
    status: 'aprovada',
    affected_residences: null,
    inputs: { rain_mm_24h: 40, laguna_level_m: 1.6, wind: 'Sudeste, 20 km/h' },
  },
  {
    id: 1,
    created_at: '2026-12-10T08:00:00-03:00',
    horizon_hours: 72,
    predicted_level_m: 3.4,
    status: 'rejeitada',
    affected_residences: null,
    inputs: { rain_mm_24h: 30, laguna_level_m: 1.5, wind: 'Norte, 15 km/h' },
  },
];
