import AsyncStorage from '@react-native-async-storage/async-storage';
import { useCallback, useEffect, useState } from 'react';

import {
  ErroHttp,
  buscarAreasDaPrevisao,
  buscarPrevisaoAtual,
  type AreasGeoJSON,
  type Previsao,
} from '@/services/api';

// :v2 = zonas do MARÉ v2 (o cache antigo, do v1, deixa de ser lido).
const CHAVE_CACHE = 'mapa:ultima-previsao:v2';

type Cache = {
  previsao: Previsao;
  areas: AreasGeoJSON;
  validada: boolean;
  salvoEm: string; // ISO
};

export type EstadoMapa =
  | { tipo: 'carregando' }
  | { tipo: 'erro' }
  | { tipo: 'sem-previsao'; atualizadoEm: Date }
  | {
      tipo: 'pronto';
      previsao: Previsao;
      areas: AreasGeoJSON;
      /** false quando nenhuma previsão foi aprovada pela Defesa Civil. */
      validada: boolean;
      /** true quando os dados vieram do aparelho, sem conexão. */
      offline: boolean;
      /** Horário da última atualização (online) ou de quando o mapa foi salvo (offline). */
      atualizadoEm: Date;
    };

async function buscarDoServidor(): Promise<Omit<Cache, 'salvoEm'> | null> {
  // Previsão de hoje (dique funcionando) do MARÉ v2: o backend escolhe a rodada mais recente
  // com previsão validada pela Defesa Civil ou, se não houver, a mais recente.
  let atual;
  try {
    atual = await buscarPrevisaoAtual('resiste', 0);
  } catch (erro) {
    if (erro instanceof ErroHttp && erro.status === 404) return null; // nenhuma rodada do v2
    throw erro;
  }
  const { previsao, validada } = atual;

  const areas = await buscarAreasDaPrevisao(previsao.id);
  return { previsao, areas, validada };
}

async function lerCache(): Promise<Cache | null> {
  try {
    const texto = await AsyncStorage.getItem(CHAVE_CACHE);
    return texto ? (JSON.parse(texto) as Cache) : null;
  } catch {
    return null;
  }
}

/** Busca o estado do mapa: servidor primeiro; sem conexão, o último mapa salvo. */
async function carregarEstado(): Promise<EstadoMapa> {
  try {
    const dados = await buscarDoServidor();
    const agora = new Date();
    if (!dados) {
      return { tipo: 'sem-previsao', atualizadoEm: agora };
    }
    const cache: Cache = { ...dados, salvoEm: agora.toISOString() };
    AsyncStorage.setItem(CHAVE_CACHE, JSON.stringify(cache)).catch(() => {});
    return { tipo: 'pronto', ...dados, offline: false, atualizadoEm: agora };
  } catch {
    // Sem conexão (ou servidor fora do ar): usa o último mapa salvo, se houver.
    const cache = await lerCache();
    if (!cache) {
      return { tipo: 'erro' };
    }
    return {
      tipo: 'pronto',
      previsao: cache.previsao,
      areas: cache.areas,
      validada: cache.validada,
      offline: true,
      atualizadoEm: new Date(cache.salvoEm),
    };
  }
}

/** Carrega a previsão do mapa e guarda a última no aparelho para uso offline. */
export function usePrevisaoMapa() {
  const [estado, setEstado] = useState<EstadoMapa>({ tipo: 'carregando' });

  useEffect(() => {
    let ativo = true;
    carregarEstado().then((novo) => {
      if (ativo) setEstado(novo);
    });
    return () => {
      ativo = false;
    };
  }, []);

  const recarregar = useCallback(() => {
    setEstado({ tipo: 'carregando' });
    carregarEstado().then(setEstado);
  }, []);

  return { estado, recarregar };
}
