import { useEffect } from 'react';
import { AppState } from 'react-native';

/**
 * Busca de novo a cada `intervaloMs` com o app aberto e sempre que ele volta do segundo plano.
 * Sem módulo de rede no projeto, é assim que o app percebe que a conexão voltou.
 */
export function useAtualizacao(buscar: () => void, intervaloMs: number) {
  useEffect(() => {
    const timer = setInterval(() => {
      if (AppState.currentState === 'active') buscar();
    }, intervaloMs);
    const evento = AppState.addEventListener('change', (estado) => {
      if (estado === 'active') buscar();
    });
    return () => {
      clearInterval(timer);
      evento.remove();
    };
  }, [buscar, intervaloMs]);
}
