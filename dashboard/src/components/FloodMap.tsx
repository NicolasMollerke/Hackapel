import { useEffect, useRef } from 'react';
import type { FeatureCollection, MultiPolygon, Polygon, Position } from 'geojson';
import {
  GeoJSONSource,
  LngLatBounds,
  Map,
  NavigationControl,
  ScaleControl,
  setWorkerUrl,
  type ExpressionSpecification,
} from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
// O MapLibre procura o worker ao lado do próprio arquivo, o que não existe depois do build do
// Vite: sem worker, nenhuma camada GeoJSON aparece. O worker é um arquivo só (sem imports).
import urlDoWorker from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';

import { COR_ACAO } from '../lib/risco';
import type { Acao } from '../services/api';

setWorkerUrl(urlDoWorker);

const PELOTAS: [number, number] = [-52.3376, -31.7654];
const VAZIO: FeatureCollection = { type: 'FeatureCollection', features: [] };
// Desenha da menos grave para a mais grave (a mais grave fica por cima).
const ORDEM: Acao[] = ['atencao', 'preparar_saida', 'evacuar'];

/** Qualquer mancha com a ação por polígono: da previsão, do ajuste ou da simulação. */
type AreasGeoJSON = FeatureCollection<Polygon | MultiPolygon, { acao: Acao }>;

type Props = {
  areas?: AreasGeoJSON | null;
  className?: string;
};

function ordenadas(areas: AreasGeoJSON): AreasGeoJSON {
  return {
    ...areas,
    features: [...areas.features].sort(
      (a, b) => ORDEM.indexOf(a.properties.acao) - ORDEM.indexOf(b.properties.acao),
    ),
  };
}

function limites(areas: AreasGeoJSON): LngLatBounds | null {
  const caixa = new LngLatBounds();
  let vazio = true;
  const visitar = (coords: Position[][]) => {
    for (const anel of coords) {
      for (const [lng, lat] of anel) {
        caixa.extend([lng, lat]);
        vazio = false;
      }
    }
  };
  for (const f of areas.features) {
    if (f.geometry.type === 'Polygon') visitar(f.geometry.coordinates);
    else f.geometry.coordinates.forEach(visitar);
  }
  return vazio ? null : caixa;
}

const corPorAcao: ExpressionSpecification = [
  'match',
  ['get', 'acao'],
  'evacuar',
  COR_ACAO.evacuar,
  'preparar_saida',
  COR_ACAO.preparar_saida,
  COR_ACAO.atencao,
];

function desenhar(map: Map, areas: AreasGeoJSON | null | undefined) {
  const fonte = map.getSource('mancha') as GeoJSONSource | undefined;
  fonte?.setData(areas ? ordenadas(areas) : VAZIO);
  const caixa = areas ? limites(areas) : null;
  if (caixa) map.fitBounds(caixa, { padding: 32, maxZoom: 15, duration: 0 });
}

/** Mapa (MapLibre + OpenStreetMap) com a mancha da previsão, colorida pela ação. */
export function FloodMap({ areas, className = 'h-full w-full' }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<Map | null>(null);
  const prontoRef = useRef(false); // fonte "mancha" já criada (evento load)
  const areasRef = useRef<AreasGeoJSON | null | undefined>(areas);

  useEffect(() => {
    if (!containerRef.current) return;

    const map = new Map({
      container: containerRef.current,
      center: PELOTAS,
      zoom: 11.5,
      style: {
        version: 8,
        sources: {
          osm: {
            type: 'raster',
            tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
            tileSize: 256,
            attribution: '© OpenStreetMap',
          },
        },
        // O fundo aparece quando o OpenStreetMap não carrega (sem internet): a mancha continua visível.
        layers: [
          { id: 'fundo', type: 'background', paint: { 'background-color': '#eff4ff' } },
          { id: 'osm', type: 'raster', source: 'osm' },
        ],
      },
    });

    map.addControl(new NavigationControl(), 'top-right');
    map.addControl(new ScaleControl({ unit: 'metric' }), 'bottom-left');

    map.on('load', () => {
      map.addSource('mancha', { type: 'geojson', data: VAZIO });
      map.addLayer({
        id: 'mancha-preenchimento',
        type: 'fill',
        source: 'mancha',
        paint: { 'fill-color': corPorAcao, 'fill-opacity': 0.45 },
      });
      map.addLayer({
        id: 'mancha-contorno',
        type: 'line',
        source: 'mancha',
        paint: { 'line-color': corPorAcao, 'line-width': 1 },
      });
      prontoRef.current = true;
      desenhar(map, areasRef.current);
    });

    mapRef.current = map;
    return () => {
      prontoRef.current = false;
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Atualiza a mancha quando a previsão muda; se o mapa ainda não carregou, o load desenha.
  useEffect(() => {
    areasRef.current = areas;
    const map = mapRef.current;
    if (map && prontoRef.current) desenhar(map, areas);
  }, [areas]);

  return <div ref={containerRef} className={className} />;
}
