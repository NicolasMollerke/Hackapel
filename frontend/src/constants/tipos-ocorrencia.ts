import type { TipoOcorrencia } from '@/services/api';

export const NOME_TIPO: Record<TipoOcorrencia, string> = {
  socorro: 'Pedido de socorro',
  ilhadas: 'Pessoas ilhadas',
  alagamento: 'Rua ou casa alagada',
  bloqueio: 'Rua bloqueada',
  abrigo: 'Preciso de abrigo',
  ajuda: 'Preciso de ajuda',
  doacao: 'Quero doar',
  relato: 'Outro relato',
};

/** Na aba Relatos. O pedido de socorro tem aba própria. */
export const TIPOS_RELATO: TipoOcorrencia[] = ['ilhadas', 'alagamento', 'bloqueio', 'abrigo', 'ajuda', 'doacao', 'relato'];
