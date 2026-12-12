import AsyncStorage from '@react-native-async-storage/async-storage';
import { useCallback, useEffect, useState } from 'react';

import type { Coordenada } from '@/lib/geo';
import { buscarSituacao, listarAlertas, type Alerta, type Situacao } from '@/services/api';

const CHAVE_CACHE = 'avisos:ultimos:v1';

type Cache = { alertas: Alerta[]; situacao: Situacao; salvoEm: string };

export type EstadoAvisos =
  | { tipo: 'carregando' }
  | { tipo: 'erro' }
  | {
      tipo: 'pronto';
      /** Alertas em vigor, do mais grave para o menos grave. */
      alertas: Alerta[];
      situacao: Situacao;
      /** true quando os dados vieram do aparelho, sem conexão. */
      offline: boolean;
      /** Horário da última atualização (online) ou de quando os avisos foram salvos (offline). */
      atualizadoEm: Date;
    };

async function lerCache(): Promise<Cache | null> {
  try {
    const texto = await AsyncStorage.getItem(CHAVE_CACHE);
    return texto ? (JSON.parse(texto) as Cache) : null;
  } catch {
    return null;
  }
}

/** Busca alertas em vigor + situação do usuário; sem conexão, os últimos salvos. */
async function carregarAvisos(posicao: Coordenada | null): Promise<EstadoAvisos> {
  try {
    const [alertas, situacao] = await Promise.all([
      listarAlertas({ emVigor: true }),
      buscarSituacao(posicao),
    ]);
    const agora = new Date();
    const cache: Cache = { alertas, situacao, salvoEm: agora.toISOString() };
    AsyncStorage.setItem(CHAVE_CACHE, JSON.stringify(cache)).catch(() => {});
    return { tipo: 'pronto', alertas, situacao, offline: false, atualizadoEm: agora };
  } catch {
    const cache = await lerCache();
    if (!cache) return { tipo: 'erro' };
    return {
      tipo: 'pronto',
      alertas: cache.alertas,
      situacao: cache.situacao,
      offline: true,
      atualizadoEm: new Date(cache.salvoEm),
    };
  }
}

/**
 * Avisos da tela Alertas. Recarrega quando a posição do usuário muda (ex.: a
 * localização chega depois da primeira carga) sem voltar para "carregando".
 */
export function useAvisos(posicao: Coordenada | null) {
  const [estado, setEstado] = useState<EstadoAvisos>({ tipo: 'carregando' });
  const [atualizando, setAtualizando] = useState(false);

  const lat = posicao?.latitude;
  const lon = posicao?.longitude;

  useEffect(() => {
    let ativo = true;
    const ponto = lat !== undefined && lon !== undefined ? { latitude: lat, longitude: lon } : null;
    carregarAvisos(ponto).then((novo) => {
      if (ativo) setEstado(novo);
    });
    return () => {
      ativo = false;
    };
  }, [lat, lon]);

  /** "Tentar de novo" (volta para carregando). */
  const recarregar = useCallback(() => {
    setEstado({ tipo: 'carregando' });
    carregarAvisos(posicao).then(setEstado);
  }, [posicao]);

  /** Puxar para atualizar (mantém os dados na tela enquanto busca). */
  const atualizar = useCallback(() => {
    setAtualizando(true);
    carregarAvisos(posicao)
      .then(setEstado)
      .finally(() => setAtualizando(false));
  }, [posicao]);

  return { estado, recarregar, atualizar, atualizando };
}
