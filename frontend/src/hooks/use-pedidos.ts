import AsyncStorage from '@react-native-async-storage/async-storage';
import { useCallback, useEffect, useSyncExternalStore } from 'react';

import { useAtualizacao } from '@/hooks/use-atualizacao';
import { CHAVE_FILA, criarFila, novoAparelho, type Resultado } from '@/lib/pedidos';
import { acompanharOcorrencia, enviarOcorrencia, ErroHttp, type ReciboOcorrencia } from '@/services/api';

const CHAVE_APARELHO = 'aparelho:v1';

/**
 * 422 é definitivo. Qualquer outro erro mantém o pedido na fila. 429 com recibo: o SOS foi gravado, só falta
 * esperar o tempo pedido pelo servidor antes de mandar mais.
 */
async function tentar(chamada: Promise<Resultado>): Promise<Resultado> {
  try {
    return await chamada;
  } catch (erro) {
    if (!(erro instanceof ErroHttp)) return { falha: 'sem-conexao' };
    if (erro.status === 429) {
      const esperaS = erro.esperaS ?? 30;
      const corpo = erro.corpo as { protocolo?: unknown } | null;
      return typeof corpo?.protocolo === 'number' ? { ...(corpo as ReciboOcorrencia), esperaS } : { falha: 'limite', esperaS };
    }
    if (erro.status === 503) return { falha: 'desligado' };
    return { falha: erro.status === 422 ? 'recusado' : 'servidor' };
  }
}

/** Sorteado uma vez e guardado. Se o armazenamento falhar, vale um da memória até o app fechar. */
let aparelhoNaMemoria: string | null = null;
async function aparelho(): Promise<string> {
  const guardado = await AsyncStorage.getItem(CHAVE_APARELHO).catch(() => null);
  if (guardado) return guardado;
  aparelhoNaMemoria ??= novoAparelho();
  await AsyncStorage.setItem(CHAVE_APARELHO, aparelhoNaMemoria).catch(() => {});
  return aparelhoNaMemoria;
}

// Uma fila só para o app inteiro: Socorro e Relatos mostram e enviam a mesma.
const fila = criarFila({
  ler: () => AsyncStorage.getItem(CHAVE_FILA),
  gravar: (texto) => AsyncStorage.setItem(CHAVE_FILA, texto),
  enviar: (envio) => tentar(enviarOcorrencia(envio)),
  acompanhar: (chave) => tentar(acompanharOcorrencia(chave)),
  aparelho,
});

export function usePedidos() {
  const pedidos = useSyncExternalStore(fila.assinar, fila.atual, fila.atual);
  const tentarAgora = useCallback(() => void fila.sincronizar(), []);
  // Relógio e volta ao app: respeitam a espera crescente depois de uma falha, sem rajada quando a rede volta.
  const automatico = useCallback(() => void fila.sincronizar({ automatico: true }), []);
  useEffect(automatico, [automatico]);
  useAtualizacao(automatico, pedidos.some((p) => p.estado === 'pendente') ? 15_000 : 60_000);
  return { pedidos, criar: fila.criar, socorro: fila.socorro, tentarAgora };
}
