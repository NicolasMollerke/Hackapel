import { lazy, Suspense, type ComponentProps } from 'react';

// O MapLibre é a maior parte do pacote: só é baixado por quem abre uma tela com mapa.
const FloodMap = lazy(() => import('./FloodMap').then((m) => ({ default: m.FloodMap })));

export function Mapa(props: ComponentProps<typeof FloodMap>) {
  return (
    <Suspense fallback={<div role="status" aria-label="Carregando o mapa" className="h-full w-full bg-light-surface-container-low animate-pulse" />}>
      <FloodMap {...props} />
    </Suspense>
  );
}
