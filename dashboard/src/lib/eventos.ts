import type { Evento } from '../services/operacoes';

const ACAO: Record<string, string> = {
  previsao_aprovada: 'aprovou a previsão', previsao_ajustada: 'ajustou a previsão', previsao_rejeitada: 'rejeitou a previsão',
  mapa_publicado: 'publicou o mapa', mapa_retirado: 'retirou o mapa', estado_diques: 'informou o estado dos diques',
  aviso_rascunho: 'preparou um rascunho de aviso', aviso_rascunho_editado: 'editou o rascunho', aviso_rascunho_descartado: 'descartou o rascunho', aviso_publicado: 'publicou o aviso', aviso_encerrado: 'encerrou o aviso',
  leitura_informada: 'informou uma medição', transporte_designado: 'definiu o motorista', transporte_em_rota: 'transporte saiu', transporte_concluido: 'transporte concluído', transporte_cancelado: 'cancelou o transporte',
  leitura_suspeita: 'marcou a medição como suspeita', ocorrencia_recebida: 'ocorrência recebida', ocorrencia_mudou: 'mudou a ocorrência',
  abrigo_criado: 'cadastrou o abrigo', abrigo_editado: 'editou o abrigo', abrigo_ocupacao: 'registrou entrada ou saída de pessoas',
  estoque_item_criado: 'criou o item de estoque', estoque_doacao: 'registrou doação', estoque_saida: 'registrou saída', estoque_transferencia: 'transferiu estoque',
  voluntario_criado: 'cadastrou pessoa voluntária', voluntario_editado: 'editou cadastro de pessoa voluntária', transporte_pedido: 'pediu transporte',
  tarefa_pedida: 'pediu uma execução do modelo', tarefa_concluida: 'execução concluída', tarefa_falhou: 'execução falhou', tarefa_cancelar: 'pediu para cancelar o treino', tarefa_cancelada: 'treino cancelado', tarefa_interrompida: 'execução interrompida', modelo_promover: 'promoveu o candidato', modelo_reverter: 'voltou à versão anterior', rodada_falhou: 'rodada falhou',
  agente_criado: 'criou o agente', agente_mudou: 'mudou o agente', configuracao_mudou: 'mudou a configuração',
};
const CAMPO: Record<string, string> = { responsavel_nome: 'responsável', situacao: 'situação', duplicada_de_id: 'repetida de', triagem_revisada: 'triagem conferida' };

const texto = (v: unknown): string =>
  v === null || v === undefined ? 'nenhum' : typeof v === 'boolean' ? (v ? 'sim' : 'não') : typeof v === 'object' ? JSON.stringify(v) : String(v).replaceAll('_', ' ');

/** O que o evento mudou, em uma linha. */
export function detalhesDoEvento(e: Evento): string {
  const { mudancas, ...resto } = (e.detalhes ?? {}) as { mudancas?: Record<string, { de: unknown; para: unknown }> } & Record<string, unknown>;
  return [
    ...Object.entries(mudancas ?? {}).map(([k, m]) => `${CAMPO[k] ?? k}: ${texto(m.de)} → ${texto(m.para)}`),
    ...Object.entries(resto).filter(([, v]) => v !== null && v !== undefined).map(([k, v]) => `${k.replaceAll('_', ' ')}: ${texto(v)}`),
  ].join('; ');
}

export const nomeDaAcao = (acao: string) => ACAO[acao] ?? acao.replaceAll('_', ' ');
export function descreverEvento(e: Evento): string {
  const d = detalhesDoEvento(e);
  return nomeDaAcao(e.acao) + (d ? ` (${d})` : '');
}
