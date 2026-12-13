import type { FeatureCollection, Geometry, Position } from 'geojson';

export type Caixa = [number, number, number, number]; // oeste, sul, leste, norte

/** Retângulo que contém as geometrias, ou null se não há nenhuma. */
export function caixaDe(geometrias: Geometry[]): Caixa | null {
  const c: Caixa = [Infinity, Infinity, -Infinity, -Infinity];
  const visitar = (x: Position | Position[] | Position[][] | Position[][][]) => {
    if (typeof x[0] === 'number') {
      const [lon, lat] = x as Position;
      c[0] = Math.min(c[0], lon);
      c[1] = Math.min(c[1], lat);
      c[2] = Math.max(c[2], lon);
      c[3] = Math.max(c[3], lat);
    } else (x as Position[][]).forEach((y) => visitar(y as Position[]));
  };
  geometrias.forEach((g) => g.type !== 'GeometryCollection' && visitar(g.coordinates));
  return Number.isFinite(c[0]) ? c : null;
}

export function pontos<T extends { lon: number; lat: number }>(lista: T[]): FeatureCollection {
  return {
    type: 'FeatureCollection',
    features: lista.map((p) => ({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [p.lon, p.lat] },
      properties: p,
    })),
  };
}

/** "Três Vendas" e "tres vendas" são iguais para a busca. */
export const semAcento = (t: string) => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
