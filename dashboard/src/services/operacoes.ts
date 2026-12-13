import type { Perfil } from '../lib/sessao';
import { pedir, type Acao, type CodigoCenario } from './api';

/* Operações e sistema. Tipos: backend/app/schemas/operacoes.py. */

const com = (method: 'POST' | 'PUT' | 'PATCH') => <T>(caminho: string, corpo: unknown) => pedir<T>(caminho, { method, body: JSON.stringify(corpo) });
const post = com('POST');
const put = com('PUT');
const patch = com('PATCH');

export type TipoOcorrencia = 'socorro' | 'ilhadas' | 'alagamento' | 'bloqueio' | 'abrigo' | 'ajuda' | 'doacao' | 'relato';
export type Prioridade = 'critica' | 'alta' | 'media' | 'baixa';
export type SituacaoOcorrencia = 'recebida' | 'em_atendimento' | 'atendida' | 'encerrada';
export type Ocorrencia = {
  id: number;
  origem: 'app' | 'central';
  tipo_original: TipoOcorrencia;
  tipo: TipoOcorrencia;
  descricao: string | null;
  pessoas: number | null;
  contato: string | null;
  endereco: string | null;
  lat: number | null;
  lon: number | null;
  precisao_m: number | null;
  microrregiao_id: number | null;
  criada_em: string;
  recebida_em: string;
  prioridade: Prioridade;
  triagem: { prioridade: Prioridade; tipo_sugerido: TipoOcorrencia; motivos: string[]; metodo: string };
  triagem_revisada: boolean;
  situacao: SituacaoOcorrencia;
  responsavel_id: number | null;
  responsavel_nome: string | null;
  duplicada_de_id: number | null;
  desfecho: string | null;
  encerrada_em: string | null;
  versao: number;
  ficticia: boolean;
  /** Toques do mesmo aparelho somados neste pedido ("Ainda preciso de ajuda"). */
  toques: number;
  ultima_em: string | null;
  /** Posição e horário de cada toque (os 50 mais recentes). */
  historico: { em: string; lat: number | null; lon: number | null; toques: number }[];
  /** agrupado, acima_do_limite, fora_da_regiao, relogio_do_aparelho: só para conferir. */
  marcas: string[];
  /** Abertas a até 200 m e 3 h: só para conferir, nada é unido sozinho. */
  proximas: number[];
};
export type MudancaOcorrencia = Partial<{
  tipo: TipoOcorrencia;
  prioridade: Prioridade;
  situacao: SituacaoOcorrencia;
  responsavel_id: number | null;
  duplicada_de_id: number;
  motivo: string;
  confirmar_triagem: boolean;
}>;

export const getOcorrencias = () => pedir<Ocorrencia[]>('/ocorrencias');
export const mudarOcorrencia = (o: Ocorrencia, m: MudancaOcorrencia) => patch<Ocorrencia>(`/ocorrencias/${o.id}`, { versao: o.versao, ...m });
export const registrarOcorrencia = (e: { tipo: TipoOcorrencia; descricao?: string; pessoas?: number; contato?: string; endereco?: string; lat?: number; lon?: number }) =>
  post<Ocorrencia>('/ocorrencias', e);
export const getResponsaveis = () => pedir<{ id: number; nome: string }[]>('/agentes/responsaveis');

export type ResumoOperacoes = Record<
  'sos_abertos' | 'sos_sem_responsavel' | 'ocorrencias_abertas' | 'abrigos_abertos' | 'vagas' | 'capacidade' | 'transportes_ativos' | 'itens_abaixo_do_minimo',
  number
>;
export const getResumoOperacoes = () => pedir<ResumoOperacoes>('/operacoes/resumo');

// ---- Abrigos
export type AbrigoEntrada = {
  nome: string;
  endereco: string;
  lat: number | null;
  lon: number | null;
  situacao: 'aberto' | 'preparando' | 'fechado';
  capacidade: number;
  acessivel: boolean;
  aceita_animais: boolean;
  recursos: string[];
  necessidades: string[];
  contato: string | null;
  observacoes: string | null;
};
export type Abrigo = AbrigoEntrada & {
  id: number;
  ocupacao: number;
  vagas: number;
  ficticio: boolean;
  atualizado_em: string;
  exposicao: { cenario: CodigoCenario; horizonte_horas: number; acao: Acao }[] | null;
};
export const getAbrigos = () => pedir<Abrigo[]>('/abrigos');
/** `versao`: o atualizado_em que a tela mostrava. Se outra pessoa mudou o abrigo depois, a API recusa (412). */
export const salvarAbrigo = (e: AbrigoEntrada, id?: number, versao?: string) =>
  id ? pedir<Abrigo>(`/abrigos/${id}`, { method: 'PUT', body: JSON.stringify(e), headers: versao ? { 'If-Match': versao } : {} }) : post<Abrigo>('/abrigos', e);
export const registrarOcupacao = (id: number, variacao: number, motivo: string) => post<Abrigo>(`/abrigos/${id}/ocupacao`, { variacao, motivo });

export type ItemEstoque = { id: number; abrigo_id: number; nome: string; unidade: string; quantidade: number; minimo: number };
export type Movimento = { id: number; item_id: number; tipo: 'doacao' | 'saida' | 'transferencia'; quantidade: number; saldo: number; origem_destino: string | null; agente_nome: string; quando: string };
export const getEstoque = () => pedir<ItemEstoque[]>('/estoque');
export const getMovimentos = () => pedir<Movimento[]>('/estoque/movimentos');
export const criarItem = (e: { abrigo_id: number; nome: string; unidade: string; minimo: number }) => post<ItemEstoque>('/estoque', e);
export const movimentar = (id: number, e: { tipo: Movimento['tipo']; quantidade: number; origem_destino?: string; destino_abrigo_id?: number }) =>
  post<Movimento>(`/estoque/${id}/movimentos`, e);

export type VoluntarioEntrada = { nome: string; contato: string | null; habilidades: string[]; dirige: boolean; disponivel: boolean; abrigo_id: number | null };
export type Voluntario = VoluntarioEntrada & { id: number; ficticio: boolean };
export const getVoluntarios = () => pedir<Voluntario[]>('/voluntarios');
export const salvarVoluntario = (e: VoluntarioEntrada, id?: number) => (id ? put<Voluntario>(`/voluntarios/${id}`, e) : post<Voluntario>('/voluntarios', e));

export type SituacaoTransporte = 'pedido' | 'designado' | 'em_rota' | 'concluido' | 'cancelado';
export type TransporteEntrada = { origem: string; abrigo_id: number; ocorrencia_id?: number; pessoas: number; precisa_acessivel: boolean; com_animais: boolean };
export type Transporte = TransporteEntrada & { id: number; situacao: SituacaoTransporte; voluntario_id: number | null; ficticio: boolean; criado_em: string; atualizado_em: string };
export const getTransportes = () => pedir<Transporte[]>('/transportes');
export const pedirTransporte = (e: TransporteEntrada) => post<Transporte>('/transportes', e);
export const mudarTransporte = (id: number, situacao: SituacaoTransporte, voluntario_id?: number) => patch<Transporte>(`/transportes/${id}`, { situacao, voluntario_id });

// ---- Sistema
export type Evento = { id: number; quando: string; agente_nome: string; acao: string; entidade: string; entidade_id: string | null; detalhes: Record<string, unknown> | null };
export const getAuditoria = (filtro: Partial<Record<'entidade' | 'entidade_id' | 'desde' | 'ate', string>> & { antes_de?: number; limite?: number }) => {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(filtro)) if (v !== undefined && v !== '') p.set(k, String(v));
  return pedir<Evento[]>(`/auditoria?${p}`);
};

export type AgenteLista = { id: number; usuario: string; nome: string; perfil: Perfil; ativo: boolean; criado_em: string };
export const getAgentes = () => pedir<AgenteLista[]>('/agentes');
export const criarAgente = (e: { usuario: string; nome: string; perfil: Perfil; senha: string }) => post<AgenteLista>('/agentes', e);
export const mudarAgente = (id: number, e: Partial<{ nome: string; perfil: Perfil; ativo: boolean; senha: string }>) => patch<AgenteLista>(`/agentes/${id}`, e);

export type Configuracao = { chave: 'atualizacao_s' | 'rodada_antiga_h' | 'abrigo_desatualizado_h'; valor: number; padrao: number; minimo: number; maximo: number; unidade: string; rotulo: string; alterada_por: string | null; alterada_em: string | null };
export const getConfiguracoes = () => pedir<Configuracao[]>('/configuracoes');
export const mudarConfiguracao = (chave: string, valor: number) => put<Configuracao[]>(`/configuracoes/${chave}`, { valor });
