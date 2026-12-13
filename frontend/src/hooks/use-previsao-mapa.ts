import AsyncStorage from '@react-native-async-storage/async-storage';
import { useCallback, useEffect, useRef, useState } from 'react';

import { useAtualizacao } from '@/hooks/use-atualizacao';
import { CHAVES_ANTIGAS, CHAVE_CACHE, lerSalvo, resolver, type EstadoMapa, type Falha } from '@/lib/mapa-publico';
import { ErroHttp, buscarMapaPublico, type MapaPublico } from '@/services/api';

// Modelo aceito no mapa salvo. O servidor decide o que publica; isto só evita reaproveitar no
// aparelho um mapa salvo de outra versão.
const MODELO = process.env.EXPO_PUBLIC_MARE_VERSAO ?? 'MARÉ v2';
const ATUALIZA_MS = 60_000;
const TENTA_DE_NOVO_MS = 15_000; // enquanto estiver sem conexão

export type { EstadoMapa };

async function consultar(): Promise<MapaPublico | Falha> {
  try {
    return await buscarMapaPublico();
  } catch (erro) {
    return erro instanceof ErroHttp ? 'servidor' : erro instanceof SyntaxError ? 'geometria' : 'sem-conexao';
  }
}

async function carregarEstado(): Promise<EstadoMapa> {
  const resposta = await consultar();
  const agora = new Date();
  const texto = await AsyncStorage.getItem(CHAVE_CACHE).catch(() => null);
  const { estado, cache } = resolver(resposta, lerSalvo(texto, agora, MODELO), agora);
  if (cache === 'apagar') AsyncStorage.removeItem(CHAVE_CACHE).catch(() => {});
  else if (cache !== 'manter') AsyncStorage.setItem(CHAVE_CACHE, JSON.stringify(cache)).catch(() => {});
  return estado;
}

/** Mapa publicado pela Defesa Civil, com a última publicação ainda válida guardada para uso offline. */
export function usePrevisaoMapa() {
  const [estado, setEstado] = useState<EstadoMapa>({ tipo: 'carregando' });
  const pedido = useRef(0); // só a resposta do pedido mais novo vale

  const atualizar = useCallback(() => {
    const meu = ++pedido.current;
    carregarEstado().then((novo) => {
      if (meu === pedido.current) setEstado(novo);
    });
  }, []);

  useEffect(() => {
    CHAVES_ANTIGAS.forEach((chave) => AsyncStorage.removeItem(chave).catch(() => {}));
    atualizar();
    return () => {
      pedido.current += 1;
    };
  }, [atualizar]);

  const comFalha = estado.tipo === 'erro' || (estado.tipo === 'pronto' && estado.offline !== null);
  useAtualizacao(atualizar, comFalha ? TENTA_DE_NOVO_MS : ATUALIZA_MS);

  const recarregar = useCallback(() => {
    setEstado({ tipo: 'carregando' });
    atualizar();
  }, [atualizar]);

  return { estado, recarregar };
}
