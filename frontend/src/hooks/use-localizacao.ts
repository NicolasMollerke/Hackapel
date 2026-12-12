import * as Location from 'expo-location';
import { useCallback, useEffect, useState } from 'react';

import type { Coordenada } from '@/lib/geo';

export type PermissaoLocalizacao = 'verificando' | 'concedida' | 'negada';

/** Posição atual do usuário (expo-location), pedindo permissão ao abrir. */
export function useLocalizacao() {
  const [permissao, setPermissao] = useState<PermissaoLocalizacao>('verificando');
  const [posicao, setPosicao] = useState<Coordenada | null>(null);

  const atualizar = useCallback(async (): Promise<Coordenada | null> => {
    try {
      const { coords } = await Location.getCurrentPositionAsync({
        accuracy: Location.Accuracy.Balanced,
      });
      const nova = { latitude: coords.latitude, longitude: coords.longitude };
      setPosicao(nova);
      return nova;
    } catch {
      return null;
    }
  }, []);

  useEffect(() => {
    let ativo = true;
    (async () => {
      try {
        const { status } = await Location.requestForegroundPermissionsAsync();
        if (!ativo) return;
        if (status !== Location.PermissionStatus.GRANTED) {
          setPermissao('negada');
          return;
        }
        setPermissao('concedida');
        // A última posição conhecida aparece na hora; a atual chega em seguida.
        const ultima = await Location.getLastKnownPositionAsync();
        if (ativo && ultima) {
          setPosicao({ latitude: ultima.coords.latitude, longitude: ultima.coords.longitude });
        }
        if (ativo) await atualizar();
      } catch {
        if (ativo) setPermissao('negada');
      }
    })();
    return () => {
      ativo = false;
    };
  }, [atualizar]);

  return { permissao, posicao, atualizar };
}
