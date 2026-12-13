import { useEffect } from 'react';
import { AppState } from 'react-native';

import { comVariacao } from '@/lib/atualizacao';

/**
 * Busca de novo a cada `intervaloMs` (±20%, para os aparelhos não voltarem todos juntos) com o app aberto e
 * sempre que ele volta do segundo plano. Sem módulo de rede no projeto, é assim que o app percebe que a conexão
 * voltou. Consultas iguais em curso viram uma só (services/api.ts).
 */
export function useAtualizacao(buscar: () => void, intervaloMs: number) {
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    const agendar = () => {
      timer = setTimeout(() => {
        if (AppState.currentState === 'active') buscar();
        agendar();
      }, comVariacao(intervaloMs));
    };
    agendar();
    const evento = AppState.addEventListener('change', (estado) => {
      if (estado === 'active') buscar();
    });
    return () => {
      clearTimeout(timer);
      evento.remove();
    };
  }, [buscar, intervaloMs]);
}
