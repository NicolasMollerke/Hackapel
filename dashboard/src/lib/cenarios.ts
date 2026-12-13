import type { CodigoCenario, Referencia } from '../services/api';

export const CENARIOS: CodigoCenario[] = ['A', 'B', 'C', 'D', 'E', 'F', 'G'];
/** G é só a faixa entre A e D: não tem mapa, mediana nem revisão. */
export const CENARIOS_CALCULAVEIS = CENARIOS.filter((c) => c !== 'G');

export const NOME_CENARIO_V2: Record<CodigoCenario, string> = {
  A: 'Proteção operando',
  B: 'Proteção parcial',
  C: 'Contenção excedida',
  D: 'Hipótese de falha',
  E: 'Bombas indisponíveis',
  F: 'Cenário composto',
  G: 'Estado desconhecido',
};

export const EXPLICACAO_CENARIO: Record<CodigoCenario, string> = {
  A: 'Diques e bombas funcionando como previsto.',
  B: 'Parte da proteção funciona; a água entra em parte das áreas protegidas.',
  C: 'A água passa por cima das defesas.',
  D: 'Como ficaria sem a proteção dos diques. É uma hipótese, não a confirmação de uma falha.',
  E: 'Bombas paradas: a chuva não é drenada. Supõe que não há bombeamento nenhum.',
  F: 'Sem diques e sem bombas, com a chuva prevista.',
  G: 'Ninguém informou o estado dos diques. Só existe a faixa entre A e D, sem valor central e sem mapa.',
};

export const NOME_REFERENCIA: Record<Referencia, string> = { porto: 'Porto', eclusa: 'Eclusa', laranjal: 'Laranjal' };

export function rotuloHoras(h: number): string {
  if (h === 0) return 'Na leitura';
  if (h < 24 || h % 24 !== 0) return `+${h} h`;
  return `+${h} h (${h / 24} ${h === 24 ? 'dia' : 'dias'})`;
}

/** "B · Proteção parcial" */
export const rotuloCenario = (c: CodigoCenario | null) => (c ? `${c} · ${NOME_CENARIO_V2[c]}` : 'Cenário não informado');
