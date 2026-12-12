import { useEffect, useRef } from 'react';
import type { FeatureCollection } from 'geojson';
import { GeoJSONSource, Map, NavigationControl, ScaleControl } from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';

const PELOTAS: [number, number] = [-52.3376, -31.7654];
const EMPTY: FeatureCollection = { type: 'FeatureCollection', features: [] };

type Props = {
  floodArea?: FeatureCollection | null;
};

export function FloodMap({ floodArea }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<Map | null>(null);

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
        layers: [{ id: 'osm', type: 'raster', source: 'osm' }],
      },
    });

    map.addControl(new NavigationControl(), 'top-right');
    map.addControl(new ScaleControl({ unit: 'metric' }), 'bottom-left');

    map.on('load', () => {
      map.addSource('flood', { type: 'geojson', data: EMPTY });
      map.addLayer({
        id: 'flood-fill',
        type: 'fill',
        source: 'flood',
        paint: { 'fill-color': '#1f6fd1', 'fill-opacity': 0.4 },
      });
      map.addLayer({
        id: 'flood-line',
        type: 'line',
        source: 'flood',
        paint: { 'line-color': '#0b4a96', 'line-width': 1.5 },
      });
    });

    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Atualiza a mancha de inundação quando a previsão selecionada muda.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const update = () => {
      const source = map.getSource('flood') as GeoJSONSource | undefined;
      source?.setData(floodArea ?? EMPTY);
    };

    if (map.isStyleLoaded() && map.getSource('flood')) update();
    else map.once('load', update);
  }, [floodArea]);

  return <div ref={containerRef} className="map" />;
}
