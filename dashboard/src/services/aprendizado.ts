import { pedir } from './api';

/* Aprendizado do modelo e execuções em segundo plano. Backend: app/routes/aprendizado.py. */

export type TipoTarefa = 'rodada' | 'aprendizado' | 'candidato';
export type Tarefa = {
  id: number;
  tipo: TipoTarefa;
  situacao: 'em_andamento' | 'concluida' | 'falhou' | 'interrompida' | 'cancelada';
  passo: number;
  passos: number;
  descricao: string;
  tentativa: number;
  mensagem: string | null;
  pedida_por: string;
  iniciada_em: string;
  atualizada_em: string;
  finalizada_em: string | null;
};
export type Novidades = { execucao_id: number | null; execucao_em: string | null; evento_id: number; tarefa: Tarefa | null };

export type DesempenhoPrazo = {
  pares: number;
  MAE_cm: number;
  vies_cm: number;
  persistencia_cm: number;
  cobertura90: number;
  validacao_cm: number | null;
  degradado: boolean;
  motivos: string[];
  nivel_alto: { pares: number; MAE_cm: number | null; cobertura90: number | null; nao_previstos: number; fora_ate_da_faixa: number; alarmes_falsos: number };
};
export type Modelo = {
  id: string;
  criado: string | null;
  treinado_ate: string | null;
  desde: string;
  previsoes: number;
  primeira_emissao: string | null;
  ultima_emissao: string | null;
  pares: number;
  desempenho: Record<string, DesempenhoPrazo>;
};
export type Comparacao = {
  situacao: string;
  dias: number;
  minimo: number;
  razao_erro?: number;
  cobertura90?: number;
  nao_previstos?: { ativo: number; candidato: number };
  eventos?: { inicio: string; fim: string; pares: number; pico: number; ativo_cm: number; candidato_cm: number; nao_previstos_ativo: number; nao_previstos_candidato: number }[];
  contra?: string[];
  aviso?: string | null;
};
export type Operacao = {
  gerado_em: string;
  ativo: string | null;
  candidato: string | null;
  previsoes_gravadas: number;
  pares: number;
  comparacao: Comparacao | null;
  /** Ausentes em arquivos gravados antes desta versão. */
  modelos?: { ativo: Modelo | null; candidato: Modelo | null };
  observacoes?: { total: number; de: string | null; ate: string | null; proximo_alvo: string | null };
  treino?: { dias_novos: number; minimo: number };
  nivel_alto_m?: number;
  /** Se uma pessoa pode promover o candidato agora, e por quê. */
  promocao?: { pode: boolean; base: 'operacao' | 'retroativa' | null; motivos: string[] };
};
export type PrazoHistorico = { horas: number; n: number; erro_cm: number; vies_cm: number; erro_pico_cm: number | null; cobertura: number | null; persistencia_cm: number };
export type BlocoHistorico = { evento: string; recorte: string; nivel_alto: boolean; prazos: PrazoHistorico[] };
/** Uma receita em um prazo. Erros em centímetros; cobertura de 0 a 1. */
export type MedidaRetro = { erro_cm: number; vies_cm: number; cobertura: number; largura_cm: number; erro_alto_cm: number | null; cobertura_alto: number | null; nao_previstos: number; fora_ate_da_faixa: number; alarmes_falsos: number };
export type PrazoRetro = {
  h: number;
  n: number;
  dias: number;
  n_alto: number;
  amostra_pequena: boolean;
  ativo: MedidaRetro;
  candidato: MedidaRetro;
  persistencia: { erro_cm: number; erro_alto_cm: number | null; nao_previstos: number };
};
export type PeriodoRetro = { id: string; nome: string; regua: string | null; de: string; ate: string; emissoes: number; prazos: PrazoRetro[] };
/** Linha: alvo, medido, ativo, ativo_lo, ativo_hi, candidato, candidato_lo, candidato_hi. */
export type LinhaCheia = [string, number, number, number, number, number, number, number];
export type SerieCheia = { id: string; nome: string; regua: string; prazos: Record<string, LinhaCheia[]> };
export type Recomendacao = { pode_promover: boolean; motivos: string[]; cheias: Record<string, Record<string, number>> };
export type Retroativa = {
  gerado_em: string;
  nivel_alto_m: number;
  minimo_amostra: number;
  receitas: { ativo: string; candidato: string };
  periodos: PeriodoRetro[];
  recomendacao: Recomendacao;
  series: SerieCheia[];
  dentro_do_treino: { previsoes: number; motivo: string };
  sem_dados: string;
  ressalva?: string;
};
export type PainelAprendizado = {
  operacao: Operacao | null;
  /** O que o modelo teria previsto, refeito depois. Nunca entra nas contas da operação. */
  retroativa: Retroativa | null;
  historico: BlocoHistorico[];
  confianca: Record<string, string>;
  livro: boolean;
  decisoes: { quando: string; acao: string; de: string | null; para: string; por: string; motivo: string }[];
  execucoes: { quando: string; status: string; avisos: string[] }[];
};

const post = <T>(caminho: string, corpo: unknown) => pedir<T>(caminho, { method: 'POST', body: JSON.stringify(corpo) });

export const getNovidades = () => pedir<Novidades>('/central/novidades');
export const getAprendizado = () => pedir<PainelAprendizado>('/aprendizado');
export const getTarefa = () => pedir<{ ligado: boolean; tarefa: Tarefa | null; estimativas_s?: Partial<Record<TipoTarefa, number>> }>('/tarefas/atual');
export const cancelarTreino = (id: number) => post<Tarefa>(`/tarefas/${id}/cancelar`, {});
export const pedirTarefa = (tipo: TipoTarefa) => post<Tarefa>('/tarefas', { tipo });
export const trocarModelo = (acao: 'promover' | 'reverter', motivo: string) => post<PainelAprendizado>(`/aprendizado/${acao}`, { motivo });
