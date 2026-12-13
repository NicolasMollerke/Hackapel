import { useMemo } from 'react';

import { useCarregar } from '../../hooks/useCarregar';
import { getMicrorregioesGeo } from '../../services/monitoramento';
import { MapaComCamadas } from '../Mapa';
import type { Camada } from '../MapaCamadas';

/** As mesmas microrregiões da lista, no mapa: clicar marca ou desmarca. */
export function MapaAreas({ selecionadas, onAlternar }: { selecionadas: Set<number>; onAlternar: (id: number) => void }) {
  const { dados, erro } = useCarregar(getMicrorregioesGeo, []);
  const camadas = useMemo<Camada[]>(() => {
    if (!dados) return [];
    const marcadas = { ...dados, features: dados.features.filter((f) => selecionadas.has(f.properties.id)) };
    return [
      { id: 'todas', tipo: 'area', dados, cor: '#4A74B4', opacidade: 0.08, clicavel: true },
      { id: 'limites', tipo: 'contorno', dados, cor: '#4F525A', tamanho: 1 },
      { id: 'marcadas', tipo: 'area', dados: marcadas, cor: '#0F2D52', opacidade: 0.5 },
    ];
  }, [dados, selecionadas]);
  if (erro) return <p role="alert" className="font-body text-label-md">Mapa: {erro.message}. Use a lista.</p>;
  return (
    <div className="h-80 rounded-md overflow-hidden border border-light-outline-variant">
      <MapaComCamadas rotulo="Mapa das microrregiões: clique para marcar. A lista abaixo faz o mesmo pelo teclado." camadas={camadas} onClicar={(c, p) => c === 'todas' && onAlternar(Number(p.id))} />
    </div>
  );
}
