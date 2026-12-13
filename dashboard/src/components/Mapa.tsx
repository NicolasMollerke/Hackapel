import { lazy, Suspense, type ComponentProps } from 'react';

// O MapLibre é a maior parte do pacote: só é baixado por quem abre uma tela com mapa.
const FloodMap = lazy(() => import('./FloodMap').then((m) => ({ default: m.FloodMap })));

const Camadas = lazy(() => import('./MapaCamadas').then((m) => ({ default: m.MapaCamadas })));

const Espera = () => (
  <div role="status" aria-label="Carregando o mapa" className="h-full w-full bg-light-surface-container-low animate-pulse" />
);

export function Mapa(props: ComponentProps<typeof FloodMap>) {
  return (
    <Suspense fallback={<Espera />}>
      <FloodMap {...props} />
    </Suspense>
  );
}

/** Mapa com várias camadas (mapa de risco, ocorrências, abrigos). */
export function MapaComCamadas(props: ComponentProps<typeof Camadas>) {
  return (
    <Suspense fallback={<Espera />}>
      <Camadas {...props} />
    </Suspense>
  );
}
