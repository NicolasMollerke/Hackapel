import type { CodigoCenario, Referencia } from '../services/api';
import type { Capacidades, ExecucaoCentral } from '../services/central';

/**
 * Por que esta previsão não pode ser ajustada, ou null se pode. As mesmas frases do backend
 * (revisoes_repositories.py e GET /capacidades), ditas antes de abrir o formulário.
 */
export function motivoSemAjuste(
  previsao: { referencia: Referencia | null; cenario: CodigoCenario | null },
  capacidades: Pick<Capacidades, 'ajuste'> | null,
): string | null {
  if (!previsao.referencia) return 'Previsão de uma rodada antiga, anterior à atualização: rode o modelo de novo';
  if (!previsao.cenario || previsao.cenario === 'G') return 'G não tem mapa próprio: escolha A a F';
  if (capacidades && !capacidades.ajuste.disponivel) return capacidades.ajuste.motivo ?? 'Este servidor não calcula ajustes: use a central local';
  return null;
}

/** Rodada gravada antes da atualização: só A e D, em 4 prazos, sem dizer a régua. Não dá para ajustar. */
export const formatoAntigo = (r: Pick<ExecucaoCentral, 'status' | 'referencia'>) => r.status === 'sucesso' && !r.referencia;
