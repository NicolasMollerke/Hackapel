import { pedir } from './api';

/* Aprendizado do modelo e execuções em segundo plano. Backend: app/routes/aprendizado.py. */

export type TipoTarefa = 'rodada' | 'aprendizado' | 'candidato';
export type Tarefa = {
  id: number;
  tipo: TipoTarefa;
  situacao: 'em_andamento' | 'concluida' | 'falhou' | 'interrompida';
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
};
export type PrazoHistorico = { horas: number; n: number; erro_cm: number; vies_cm: number; erro_pico_cm: number | null; cobertura: number | null; persistencia_cm: number };
export type BlocoHistorico = { evento: string; recorte: string; nivel_alto: boolean; prazos: PrazoHistorico[] };
export type PainelAprendizado = {
  operacao: Operacao | null;
  historico: BlocoHistorico[];
  confianca: Record<string, string>;
  livro: boolean;
  decisoes: { quando: string; acao: string; de: string | null; para: string; por: string; motivo: string }[];
  execucoes: { quando: string; status: string; avisos: string[] }[];
};

const post = <T>(caminho: string, corpo: unknown) => pedir<T>(caminho, { method: 'POST', body: JSON.stringify(corpo) });

export const getNovidades = () => pedir<Novidades>('/central/novidades');
export const getAprendizado = () => pedir<PainelAprendizado>('/aprendizado');
export const getTarefa = () => pedir<{ ligado: boolean; tarefa: Tarefa | null }>('/tarefas/atual');
export const pedirTarefa = (tipo: TipoTarefa) => post<Tarefa>('/tarefas', { tipo });
export const trocarModelo = (acao: 'promover' | 'reverter', motivo: string) => post<PainelAprendizado>(`/aprendizado/${acao}`, { motivo });
