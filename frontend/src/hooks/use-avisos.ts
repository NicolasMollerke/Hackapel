import AsyncStorage from '@react-native-async-storage/async-storage';
import { useCallback, useEffect, useState } from 'react';

import { useAtualizacao } from '@/hooks/use-atualizacao';
import type { Coordenada } from '@/lib/geo';
import { avisosEmVigor } from '@/lib/mapa-publico';
import { ErroHttp, buscarSituacao, listarAlertas, type Alerta, type Situacao } from '@/services/api';

const CHAVE_CACHE = 'avisos:ultimos:v2';

type Cache = { alertas: Alerta[]; situacao: Situacao; salvoEm: string };

export type EstadoAvisos =
  | { tipo: 'carregando' }
  | { tipo: 'erro'; semConexao: boolean }
  | {
      tipo: 'pronto';
      /** Alertas em vigor, do mais grave para o menos grave. */
      alertas: Alerta[];
      situacao: Situacao;
      /** true quando os dados vieram do aparelho, sem conexão. */
      offline: boolean;
      /** Com offline: true, se foi falta de conexão; false, se o servidor respondeu com erro. */
      semConexao: boolean;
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
    return { tipo: 'pronto', alertas, situacao, offline: false, semConexao: false, atualizadoEm: agora };
  } catch (erro) {
    const semConexao = !(erro instanceof ErroHttp);
    const cache = await lerCache();
    if (!cache) return { tipo: 'erro', semConexao };
    // Avisos vencidos desde que foram salvos deixam de valer, e a situação da região junto.
    const alertas = avisosEmVigor(cache.alertas, new Date());
    const situacao = alertas.some((a) => a.id === cache.situacao.alerta_id)
      ? cache.situacao
      : { ...cache.situacao, acao: null, alerta_id: null };
    return {
      tipo: 'pronto',
      alertas,
      situacao,
      offline: true,
      semConexao,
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

  /** Atualização automática: não mexe no indicador de "puxar para atualizar". */
  const buscar = useCallback(() => {
    carregarAvisos(posicao).then(setEstado);
  }, [posicao]);
  const comFalha = estado.tipo === 'erro' || (estado.tipo === 'pronto' && estado.offline);
  useAtualizacao(buscar, comFalha ? 15_000 : 60_000);

  return { estado, recarregar, atualizar, atualizando };
}
