import AsyncStorage from '@react-native-async-storage/async-storage';
import { useCallback, useEffect, useState } from 'react';

import { useAtualizacao } from '@/hooks/use-atualizacao';
import { ErroHttp, listarAbrigos, type AbrigoPublico } from '@/services/api';

const CHAVE = 'abrigos:v1';

export type EstadoAbrigos =
  | { tipo: 'carregando' }
  | { tipo: 'erro'; semConexao: boolean }
  | { tipo: 'pronto'; abrigos: AbrigoPublico[]; offline: boolean; atualizadoEm: Date };

async function carregar(): Promise<EstadoAbrigos> {
  try {
    const abrigos = await listarAbrigos();
    const agora = new Date();
    AsyncStorage.setItem(CHAVE, JSON.stringify({ abrigos, salvoEm: agora.toISOString() })).catch(() => {});
    return { tipo: 'pronto', abrigos, offline: false, atualizadoEm: agora };
  } catch (erro) {
    try {
      const salvo = JSON.parse((await AsyncStorage.getItem(CHAVE)) ?? 'null');
      if (Array.isArray(salvo?.abrigos)) return { tipo: 'pronto', abrigos: salvo.abrigos, offline: true, atualizadoEm: new Date(salvo.salvoEm) };
    } catch {
      // cache ilegível: cai no erro
    }
    return { tipo: 'erro', semConexao: !(erro instanceof ErroHttp) };
  }
}

export function useAbrigos() {
  const [estado, setEstado] = useState<EstadoAbrigos>({ tipo: 'carregando' });
  const atualizar = useCallback(() => void carregar().then(setEstado), []);
  useEffect(atualizar, [atualizar]);
  useAtualizacao(atualizar, estado.tipo === 'pronto' && !estado.offline ? 60_000 : 15_000);
  return { estado, atualizar };
}
