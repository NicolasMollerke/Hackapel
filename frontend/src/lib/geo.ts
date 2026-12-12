import { booleanPointInPolygon } from '@turf/boolean-point-in-polygon';
import type { LatLng } from 'react-native-maps';

import { ORDEM_GRAVIDADE } from '@/constants/acoes';
import type { Acao, AreaFeature } from '@/services/api';

export type Coordenada = { latitude: number; longitude: number };

/** Ação mais grave entre as áreas que contêm o ponto (considera buracos), ou null. */
export function acaoNoPonto(ponto: Coordenada, areas: AreaFeature[]): Acao | null {
  const lngLat = [ponto.longitude, ponto.latitude];
  const acoes = new Set(
    areas.filter((area) => booleanPointInPolygon(lngLat, area)).map((a) => a.properties.acao),
  );
  return ORDEM_GRAVIDADE.find((acao) => acoes.has(acao)) ?? null;
}

export type PoligonoMapa = { key: string; coordinates: LatLng[]; holes: LatLng[][] };

/** Converte Polygon/MultiPolygon do GeoJSON em polígonos do react-native-maps (com buracos). */
export function poligonosDaArea(area: AreaFeature): PoligonoMapa[] {
  const { geometry } = area;
  const poligonos = geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.coordinates;
  return poligonos.map(([contorno, ...buracos], i) => ({
    key: `${area.properties.area_id}-${i}`,
    coordinates: contorno.map(paraLatLng),
    holes: buracos.map((anel) => anel.map(paraLatLng)),
  }));
}

function paraLatLng([longitude, latitude]: number[]): LatLng {
  return { latitude, longitude };
}

/** "#B91C1C" + 0.35 -> "rgba(185, 28, 28, 0.35)" */
export function corTranslucida(hex: string, opacidade: number): string {
  const n = parseInt(hex.replace('#', ''), 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${opacidade})`;
}
