import type { PainelResumo } from '../services/api';

/** Momento da rodada de onde vêm os números (a execução com sucesso mais recente). */
export function rodadaDoResumo(resumo: PainelResumo): string | null {
  return resumo.execucao.id === resumo.dados_execucao_id ? resumo.execucao.iniciada_em : resumo.gerado_em;
}
