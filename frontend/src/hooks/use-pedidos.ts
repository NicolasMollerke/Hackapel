import AsyncStorage from '@react-native-async-storage/async-storage';
import { useCallback, useEffect, useSyncExternalStore } from 'react';

import { useAtualizacao } from '@/hooks/use-atualizacao';
import { CHAVE_FILA, criarFila, type Resultado } from '@/lib/pedidos';
import { acompanharOcorrencia, enviarOcorrencia, ErroHttp } from '@/services/api';

/** 422 é definitivo. Qualquer outro erro mantém o pedido na fila. */
async function tentar(chamada: Promise<Resultado>): Promise<Resultado> {
  try {
    return await chamada;
  } catch (erro) {
    if (!(erro instanceof ErroHttp)) return { falha: 'sem-conexao' };
    if (erro.status === 503) return { falha: 'desligado' };
    return { falha: erro.status === 422 ? 'recusado' : 'servidor' };
  }
}

// Uma fila só para o app inteiro: Socorro e Relatos mostram e enviam a mesma.
const fila = criarFila({
  ler: () => AsyncStorage.getItem(CHAVE_FILA),
  gravar: (texto) => AsyncStorage.setItem(CHAVE_FILA, texto),
  enviar: (envio) => tentar(enviarOcorrencia(envio)),
  acompanhar: (chave) => tentar(acompanharOcorrencia(chave)),
});

export function usePedidos() {
  const pedidos = useSyncExternalStore(fila.assinar, fila.atual, fila.atual);
  const tentarAgora = useCallback(() => void fila.sincronizar(), []);
  useEffect(tentarAgora, [tentarAgora]);
  useAtualizacao(tentarAgora, pedidos.some((p) => p.estado === 'pendente') ? 15_000 : 60_000);
  return { pedidos, criar: fila.criar, tentarAgora };
}
