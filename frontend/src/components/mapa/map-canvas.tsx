import { cssInterop } from 'nativewind';
import { useImperativeHandle, useMemo, useRef } from 'react';
import MapView, { Polygon } from 'react-native-maps';

import { ORDEM_GRAVIDADE, ACOES } from '@/constants/acoes';
import { mapFillOpacity } from '@/constants/design-tokens';
import { PELOTAS, ZOOM_USUARIO } from '@/constants/mapa';
import { useModoAcessivel } from '@/hooks/use-modo-acessivel';
import { corTranslucida, poligonosDaArea } from '@/lib/geo';

import type { MapCanvasProps } from './types';

// MapView não é componente do React Native: registra className -> style.
cssInterop(MapView, { className: 'style' });

/** Mapa real (react-native-maps) com as áreas da previsão desenhadas por ação. */
export function MapCanvas({
  ref,
  areas,
  mostrarPrevisao,
  mostrarUsuario,
  onSelecionarArea,
}: MapCanvasProps) {
  const { menosMovimento } = useModoAcessivel();
  const mapRef = useRef<MapView>(null);

  useImperativeHandle(ref, () => ({
    centralizar: (ponto) => mapRef.current?.animateToRegion({ ...ponto, ...ZOOM_USUARIO }, menosMovimento ? 0 : 600),
  }));

  // As mais graves por último, para ficarem por cima.
  const poligonos = useMemo(
    () =>
      [...areas]
        .sort(
          (a, b) =>
            ORDEM_GRAVIDADE.indexOf(b.properties.acao) - ORDEM_GRAVIDADE.indexOf(a.properties.acao),
        )
        .flatMap((area) =>
          poligonosDaArea(area).map((p) => ({ ...p, acao: area.properties.acao })),
        ),
    [areas],
  );

  return (
    <MapView
      ref={mapRef}
      className="absolute inset-0"
      initialRegion={PELOTAS}
      showsUserLocation={mostrarUsuario}
      showsMyLocationButton={false}
      toolbarEnabled={false}
      accessibilityLabel="Mapa de áreas de risco de enchente em Pelotas">
      {mostrarPrevisao &&
        poligonos.map(({ key, coordinates, holes, acao }) => (
          <Polygon
            key={key}
            coordinates={coordinates}
            holes={holes.length > 0 ? holes : undefined}
            fillColor={corTranslucida(ACOES[acao].cor, mapFillOpacity)}
            strokeColor={ACOES[acao].cor}
            strokeWidth={2}
            tappable
            onPress={() => onSelecionarArea(acao)}
          />
        ))}
    </MapView>
  );
}
