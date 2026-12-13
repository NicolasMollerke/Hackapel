// SOS agrupado no servidor (backend/app/repositories/operacoes_repositories.py): toques e marcas.
import type { Ocorrencia } from '../services/operacoes.ts';
import { fmtDataHora } from './formato.ts';

/** Marcas que o servidor põe para uma pessoa conferir. Nenhuma tira o pedido da fila. */
export const NOME_MARCA: Record<string, string> = {
  agrupado: 'Toques agrupados',
  acima_do_limite: 'Acima do limite de envios',
  fora_da_regiao: 'Fora da região',
  relogio_do_aparelho: 'Relógio do aparelho errado',
};

/** "10 toques · primeiro 13/12 09:00 · último 13/12 09:09", ou null com um toque só. */
export function resumoToques(o: Pick<Ocorrencia, 'toques' | 'criada_em' | 'ultima_em'>): string | null {
  if (o.toques <= 1) return null;
  return `${o.toques} toques · primeiro ${fmtDataHora(o.criada_em)} · último ${fmtDataHora(o.ultima_em ?? o.criada_em)}`;
}
