import type { Tarefa } from '../services/aprendizado';

/* Andamento do treino em palavras. */

export const minutos = (s: number): string => (s < 60 ? 'menos de 1 min' : `${Math.round(s / 60)} min`);

/** "há 3 min; costuma levar 8 min". Passou do previsto, diz isso em vez de prometer um fim. */
export function tempoDoTreino(t: Pick<Tarefa, 'iniciada_em'>, estimativa_s: number | undefined, agora: number): string {
  const s = Math.max(0, (agora - Date.parse(t.iniciada_em)) / 1000);
  const ha = `Começou há ${minutos(s)}`;
  if (!estimativa_s) return `${ha}.`;
  return s <= estimativa_s ? `${ha}; costuma levar cerca de ${minutos(estimativa_s)}.` : `${ha}. Está demorando mais que o costume (${minutos(estimativa_s)}).`;
}

/** Por que o botão não pode ser usado agora, ou null. */
export function porQueNaoTreinar(treino: { disponivel: boolean; motivo: string | null }, tarefa: Pick<Tarefa, 'situacao' | 'tipo'> | null): string | null {
  if (!treino.disponivel) return treino.motivo ?? 'Treino disponível só na central local';
  if (tarefa?.situacao === 'em_andamento' && tarefa.tipo !== 'candidato') return 'Espere a execução em andamento terminar.';
  return null;
}
