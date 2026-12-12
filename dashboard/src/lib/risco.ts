import type { Acao, Cenario, NivelTempo, StatusPrevisao } from '../services/api';

/** Gatilho de saturação do modelo (GATILHO_SATURACAO_M em backend/ML/modelo.py). */
export const GATILHO_SATURACAO_M = 2.0;

export const NOME_CENARIO: Record<Cenario, string> = {
  resiste: 'Dique funcionando',
  falha: 'Sem dique',
};

export const NOME_ACAO: Record<Acao, string> = {
  evacuar: 'Evacuar',
  preparar_saida: 'Preparar saída',
  atencao: 'Atenção',
};

export const CLASSE_ACAO: Record<Acao, string> = {
  evacuar: 'bg-risk-evacuate text-on-risk-evacuate',
  preparar_saida: 'bg-risk-prepare text-on-risk-prepare',
  atencao: 'bg-risk-attention text-on-risk-attention',
};

/** Cores das manchas no mapa (mesmas do tema). */
export const COR_ACAO: Record<Acao, string> = {
  evacuar: '#B91C1C',
  preparar_saida: '#AC3400',
  atencao: '#805600',
};

/**
 * Ação pela profundidade média, com a mesma regra do importar_motor.py: as faixas do modelo
 * (np.digitize em [0, 0,5, 1, 2]) são "ate 0,5 m" -> atenção, "0,5 a 1 m" -> preparar saída,
 * "1 a 2 m" e "mais de 2 m" -> evacuar.
 */
export function acaoPorProfundidade(profundidade: number): Acao {
  if (profundidade >= 1) return 'evacuar';
  if (profundidade >= 0.5) return 'preparar_saida';
  return 'atencao';
}

export const CLASSE_NIVEL_TEMPO: Record<NivelTempo, string> = {
  verde: 'bg-risk-normal text-on-risk-normal',
  amarelo: 'bg-risk-attention text-on-risk-attention',
  laranja: 'bg-risk-prepare text-on-risk-prepare',
  vermelho: 'bg-risk-evacuate text-on-risk-evacuate',
};

export const NOME_STATUS: Record<StatusPrevisao, string> = {
  pendente: 'Pendente',
  aprovada: 'Aprovada',
  ajustada: 'Ajustada',
  rejeitada: 'Rejeitada',
};

export const CLASSE_STATUS: Record<StatusPrevisao, string> = {
  pendente: 'bg-light-surface-container text-light-primary',
  aprovada: 'bg-risk-normal-container text-on-risk-normal-container',
  ajustada: 'bg-risk-attention-container text-on-risk-attention-container',
  rejeitada: 'bg-risk-evacuate-container text-on-risk-evacuate-container',
};
