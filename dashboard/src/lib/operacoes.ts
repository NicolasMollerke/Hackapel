import type { Ocorrencia, Prioridade, SituacaoOcorrencia, SituacaoTransporte, TipoOcorrencia } from '../services/operacoes';
import { COR_ACAO } from './risco';

export const NOME_TIPO: Record<TipoOcorrencia, string> = {
  socorro: 'Pedido de socorro', ilhadas: 'Pessoas ilhadas', alagamento: 'Alagamento', bloqueio: 'Rua bloqueada',
  abrigo: 'Precisa de abrigo', ajuda: 'Pedido de ajuda', doacao: 'Doação', relato: 'Relato',
};
export const NOME_PRIORIDADE: Record<Prioridade, string> = { critica: 'Crítica', alta: 'Alta', media: 'Média', baixa: 'Baixa' };
export const CLASSE_PRIORIDADE: Record<Prioridade, string> = {
  critica: 'bg-risk-evacuate text-on-risk-evacuate',
  alta: 'bg-risk-prepare text-on-risk-prepare',
  media: 'bg-risk-attention-container text-on-risk-attention-container',
  baixa: 'bg-light-surface-container text-light-on-surface',
};
export const COR_PRIORIDADE: Record<Prioridade, string> = {
  critica: COR_ACAO.evacuar, alta: COR_ACAO.preparar_saida, media: COR_ACAO.atencao, baixa: '#4F525A',
};
export const NOME_SITUACAO: Record<SituacaoOcorrencia, string> = {
  recebida: 'Recebida', em_atendimento: 'Em atendimento', atendida: 'Atendida', encerrada: 'Encerrada',
};
export const NOME_TRANSPORTE: Record<SituacaoTransporte, string> = {
  pedido: 'Pedido', designado: 'Com motorista', em_rota: 'Em rota', concluido: 'Concluído', cancelado: 'Cancelado',
};
export const aberta = (o: Ocorrencia) => o.situacao === 'recebida' || o.situacao === 'em_atendimento';
/** SOS pelo tipo enviado ou atual, ou qualquer pedido marcado como crítico. */
export const ehSos = (o: Ocorrencia) =>
  [o.tipo, o.tipo_original].some((t) => t === 'socorro' || t === 'ilhadas') || o.prioridade === 'critica';

/** "cama, banho" -> ["cama", "banho"] */
export const separar = (texto: string) => texto.split(',').map((t) => t.trim()).filter(Boolean);

export function haQuanto(iso: string, agora: Date): string {
  const min = Math.max(0, Math.round((agora.getTime() - Date.parse(iso)) / 60_000));
  if (min < 60) return `há ${min} min`;
  return min < 48 * 60 ? `há ${Math.floor(min / 60)} h` : `há ${Math.floor(min / 1440)} dias`;
}
