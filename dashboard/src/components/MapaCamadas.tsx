import { useEffect, useRef, useState } from 'react';
import type { FeatureCollection } from 'geojson';
import {
  GeoJSONSource,
  Map,
  NavigationControl,
  ScaleControl,
  setWorkerUrl,
  type ExpressionSpecification,
  type MapGeoJSONFeature,
} from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import urlDoWorker from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';

import type { Caixa } from '../lib/geo';

setWorkerUrl(urlDoWorker);

export type Cor = string | ExpressionSpecification;
export type Camada = {
  id: string;
  tipo: 'area' | 'contorno' | 'ponto';
  dados: FeatureCollection;
  cor: Cor;
  opacidade?: number;
  tracejado?: boolean;
  /** Contorno: largura da linha. Ponto: raio. */
  tamanho?: number;
  /** Responde ao clique. */
  clicavel?: boolean;
};
type Props = {
  /** Na ordem de desenho: a última fica por cima. */
  camadas: Camada[];
  /** Enquadra quando o objeto muda. */
  foco?: { caixa: Caixa } | null;
  base?: boolean;
  onClicar?: (camada: string, propriedades: MapGeoJSONFeature['properties'], ponto: [number, number]) => void;
  rotulo: string;
};

const ATRIBUICAO = '© OpenStreetMap';

function aplicar(map: Map, camadas: Camada[]) {
  const ids = new Set(camadas.map((c) => c.id));
  for (const l of map.getStyle().layers) {
    if (l.id.startsWith('c:') && !ids.has(l.id.slice(2))) {
      map.removeLayer(l.id);
      map.removeSource(l.id);
    }
  }
  for (const c of camadas) {
    const id = `c:${c.id}`;
    const fonte = map.getSource(id) as GeoJSONSource | undefined;
    if (!fonte) {
      map.addSource(id, { type: 'geojson', data: c.dados });
      if (c.tipo === 'area') {
        map.addLayer({ id, type: 'fill', source: id, paint: { 'fill-color': c.cor, 'fill-opacity': c.opacidade ?? 0.5 } });
      } else if (c.tipo === 'contorno') {
        map.addLayer({
          id,
          type: 'line',
          source: id,
          paint: {
            'line-color': c.cor,
            'line-width': c.tamanho ?? 1.5,
            'line-opacity': c.opacidade ?? 1,
            ...(c.tracejado ? { 'line-dasharray': [3, 2] } : {}),
          },
        });
      } else {
        map.addLayer({
          id,
          type: 'circle',
          source: id,
          paint: {
            'circle-color': c.cor,
            'circle-radius': c.tamanho ?? 6,
            'circle-opacity': c.opacidade ?? 1,
            'circle-stroke-color': '#ffffff',
            'circle-stroke-width': 2,
          },
        });
      }
    } else {
      fonte.setData(c.dados);
      if (c.tipo === 'area') map.setPaintProperty(id, 'fill-color', c.cor);
    }
    map.moveLayer(id); // refaz a ordem da lista
  }
}

/** Mapa com as camadas que a tela pedir. As geometrias vêm da nossa API: funcionam sem o mapa-base. */
export function MapaCamadas({ camadas, foco = null, base = true, onClicar, rotulo }: Props) {
  const caixaRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<Map | null>(null);
  const [pronto, setPronto] = useState(false);
  const [baseFalhou, setBaseFalhou] = useState(false);
  const atual = useRef({ camadas, onClicar });

  useEffect(() => {
    atual.current = { camadas, onClicar };
  });

  useEffect(() => {
    if (!caixaRef.current) return;
    const map = new Map({
      container: caixaRef.current,
      center: [-52.3376, -31.7654],
      zoom: 11.5,
      style: {
        version: 8,
        sources: {
          osm: { type: 'raster', tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'], tileSize: 256, attribution: ATRIBUICAO },
        },
        layers: [
          { id: 'fundo', type: 'background', paint: { 'background-color': '#eff4ff' } },
          { id: 'osm', type: 'raster', source: 'osm', paint: { 'raster-saturation': -0.6, 'raster-opacity': 0.75 } },
        ],
      },
    });
    map.addControl(new NavigationControl({ showCompass: false }), 'top-right');
    map.addControl(new ScaleControl({ unit: 'metric' }), 'bottom-left');
    map.on('load', () => setPronto(true));
    map.on('error', (e) => (e as { sourceId?: string }).sourceId === 'osm' && setBaseFalhou(true));
    map.on('data', (e) => {
      const d = e as { sourceId?: string; tile?: { state?: string } };
      if (d.sourceId === 'osm' && d.tile?.state === 'loaded') setBaseFalhou(false);
    });
    const alvos = (x: number, y: number) => {
      const ids = atual.current.camadas.filter((c) => c.clicavel).map((c) => `c:${c.id}`).filter((id) => map.getLayer(id));
      const perto: [[number, number], [number, number]] = [[x - 8, y - 8], [x + 8, y + 8]];
      const pontos = atual.current.camadas.filter((c) => c.clicavel && c.tipo === 'ponto').map((c) => `c:${c.id}`).filter((id) => map.getLayer(id));
      return [
        ...(pontos.length ? map.queryRenderedFeatures(perto, { layers: pontos }) : []),
        ...(ids.length ? map.queryRenderedFeatures([x, y], { layers: ids }) : []),
      ];
    };
    map.on('click', (e) => {
      const f = alvos(e.point.x, e.point.y)[0];
      atual.current.onClicar?.(f ? f.layer.id.slice(2) : '', f?.properties ?? {}, [e.lngLat.lng, e.lngLat.lat]);
    });
    map.on('mousemove', (e) => {
      map.getCanvas().style.cursor = alvos(e.point.x, e.point.y).length ? 'pointer' : '';
    });
    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
      setPronto(false);
    };
  }, []);

  useEffect(() => {
    if (pronto && mapRef.current) aplicar(mapRef.current, camadas);
  }, [pronto, camadas]);

  useEffect(() => {
    if (pronto) mapRef.current?.setLayoutProperty('osm', 'visibility', base ? 'visible' : 'none');
  }, [pronto, base]);

  useEffect(() => {
    if (pronto && foco) mapRef.current?.fitBounds(foco.caixa, { padding: 48, maxZoom: 15, duration: 400 });
  }, [pronto, foco]);

  return (
    <div className="relative h-full w-full">
      <div ref={caixaRef} role="region" aria-label={rotulo} className="h-full w-full" />
      {base && baseFalhou && (
        <span role="status" className="absolute left-gutter-sm top-gutter-sm rounded bg-light-surface-container-lowest border border-light-outline-variant px-gutter-sm py-gutter-xs font-body text-label-sm">
          Sem o mapa de ruas (OpenStreetMap). As áreas continuam corretas.
        </span>
      )}
    </div>
  );
}
