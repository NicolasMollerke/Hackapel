import type { Ref } from 'react';

import type { Coordenada } from '@/lib/geo';
import type { Acao, AreaFeature } from '@/services/api';

/** Ações que a tela Mapa pode pedir ao mapa (iguais no nativo e na web). */
export type MapCanvasHandle = {
  centralizar: (ponto: Coordenada) => void;
};

export type MapCanvasProps = {
  ref?: Ref<MapCanvasHandle>;
  areas: AreaFeature[];
  mostrarPrevisao: boolean;
  mostrarUsuario: boolean;
  onSelecionarArea: (acao: Acao) => void;
};
