import { getRodada, getRodadas, type ExecucaoCentral, type Rodada } from '../services/central';
import { useCarregar, type Carregamento } from './useCarregar';
import { useSelecao } from './useSelecao';

export type CargaRodada = Carregamento<{ rodadas: ExecucaoCentral[]; rodada: Rodada | null }>;

/** A rodada escolhida (ou a mais recente com sucesso) e a lista de tentativas. `versao` força a recarga. */
export function useRodada(versao = 0): CargaRodada {
  const { rodada: escolhida } = useSelecao();
  return useCarregar(async () => {
    const rodadas = await getRodadas();
    const id = escolhida ?? rodadas.find((r) => r.status === 'sucesso')?.id;
    return { rodadas, rodada: id ? await getRodada(id) : null };
  }, [escolhida, versao]);
}
