import type { FeatureCollection, MultiPolygon, Polygon } from 'geojson';

import type { Agente, Perfil } from '../lib/sessao';
import {
  pedir,
  type Acao,
  type CodigoCenario,
  type Decimal,
  type Decisao,
  type Previsao,
  type Referencia,
  type StatusExecucao,
  type StatusPrevisao,
} from './api';

/* Chamadas internas da central. Tipos: backend/app/schemas/central.py e revisao.py. */

const enviar = <T>(caminho: string, corpo: unknown) =>
  pedir<T>(caminho, { method: 'POST', body: JSON.stringify(corpo) });

// ---- Acesso
export type Sistema = {
  demo: boolean;
  versao_exibida: string;
  agentes_demo: { usuario: string; nome: string; perfil: Perfil; senha: string }[];
};
export const getSistema = () => pedir<Sistema>('/sistema');
export const entrar = (usuario: string, senha: string) =>
  enviar<{ token: string; expira_em: string; agente: Agente }>('/sessao', { usuario, senha });
export const quemSou = () => pedir<Agente>('/sessao');
export const sair = () => pedir<null>('/sessao', { method: 'DELETE' });

// ---- O que este servidor calcula
export type Capacidade = { disponivel: boolean; motivo: string | null };
export type Capacidades = { ajuste: Capacidade; rodar_modelo: Capacidade; treino: Capacidade; detalhe: string | null };
export const getCapacidades = () => pedir<Capacidades>('/capacidades');

// ---- Rodadas
export type ExecucaoCentral = {
  id: number;
  iniciada_em: string;
  finalizada_em: string | null;
  versao_modelo: string | null;
  regua_m: Decimal | null;
  referencia: Referencia | null;
  regua_medida_em: string | null;
  qualidade_regua: string | null;
  fonte_regua: string | null;
  status: StatusExecucao;
  etapa_erro: string | null;
  mensagem: string | null;
  previsao_tempo_baixada_em: string | null;
  limpa_em: string | null;
};
export type Quantis = { p05: number | null; p50: number | null; p95: number | null };
export type CenarioRodada = {
  previsao_id: number;
  nome: string;
  status: StatusPrevisao;
  domicilios: Quantis;
  esperado: number | null;
  derivada_id: number | null;
};
export type HorizonteRodada = {
  horizonte_horas: number;
  alvo_em: string | null;
  nivel: Quantis;
  prob_atencao: number | null;
  chuva_24h_mm: number | null;
  confiabilidade: string | null;
  cobertura_em_cheia: number | null;
  cenarios: Partial<Record<CodigoCenario, CenarioRodada>>;
};
export type Rodada = {
  execucao: ExecucaoCentral;
  cota_atencao_m: number | null;
  avisos: string[];
  limites: string[];
  do_v1: string[];
  estado_protecao: { diques: string; cenario: CodigoCenario; bombas_fracao_disponivel: number | null; fonte: string | null } | null;
  modelo_nivel: string | null;
  horizontes: HorizonteRodada[];
};
export const getRodadas = (todas = false) => pedir<ExecucaoCentral[]>(`/rodadas${todas ? '?todas_versoes=true' : ''}`);
export const getRodada = (id: number) => pedir<Rodada>(`/rodadas/${id}`);

export type MicrorregiaoImpacto = {
  id?: number | null;
  codigo: string;
  nome: string;
  macrorregiao?: string | null;
  domicilios: number;
  prob_media?: number | null;
  prof_media_m?: number | null;
};
export type Infraestrutura = { nome: string; tipo: string; lon: number; lat: number; prob: number };
export type Detalhes = {
  previsao_id: number;
  tipo_impacto: string;
  nota: string | null;
  microrregioes: MicrorregiaoImpacto[];
  infraestrutura: Infraestrutura[];
};
export const getDetalhes = (id: number) => pedir<Detalhes>(`/previsoes/${id}/detalhes`);
export const getPrevisoesAprovadas = () => pedir<Previsao[]>('/previsoes?status=aprovada&limite=200');

// ---- Ajuste, revisão e simulação
export type Ajuste = { nivel_ajustado_m?: number; cenario?: CodigoCenario; chuva_mm?: number; bombas?: number };
export type Diferenca = { antes: number; depois: number; absoluta: number; percentual: number | null };
export type Diferencas = {
  domicilios: Diferenca;
  area_km2: Diferenca;
  microrregioes: ({ codigo: string; nome: string } & Diferenca)[];
  infraestrutura: { entram: string[]; saem: string[] };
};
export type AreasImpacto = FeatureCollection<
  Polygon | MultiPolygon,
  { acao: Acao; profundidade?: string; area_km2?: number }
>;
/** Impacto CONDICIONAL a um nível fixo. Não confundir com a distribuição da rodada. */
export type Impacto = {
  parametros: { regua: Referencia; cenario: CodigoCenario; nivel_mm: number; chuva_mm: number; bombas: number };
  nome_cenario: string;
  domicilios: number;
  microrregioes: MicrorregiaoImpacto[];
  infraestrutura: Infraestrutura[];
  areas: AreasImpacto;
};
export const previaAjuste = (id: number, ajuste: Ajuste) =>
  enviar<{ original: Impacto; ajustada: Impacto; diferencas: Diferencas }>(`/previsoes/${id}/ajuste/previa`, ajuste);

export type RevisaoSaida = {
  id: number;
  previsao_id: number;
  decisao: Decisao;
  justificativa: string;
  revisor_nome: string;
  revisada_em: string;
  previsao_derivada_id: number | null;
  diferencas: Diferencas | null;
  status_previsao: StatusPrevisao;
};
export const revisarPrevisao = (id: number, entrada: { decisao: Decisao; justificativa: string } & Ajuste) =>
  enviar<RevisaoSaida>(`/previsoes/${id}/revisao`, entrada);

export type SimulacaoEntrada = {
  nivel_m: number;
  referencia: Referencia;
  cenario_a: CodigoCenario;
  cenario_b: CodigoCenario;
  chuva_mm: number;
  bombas?: number;
};
export const simular = (entrada: SimulacaoEntrada) =>
  enviar<{ simulacao: true; a: Impacto; b: Impacto; diferencas: Diferencas }>('/simulacoes', entrada);

// ---- Publicação do mapa
export type Publicacao = {
  id: number;
  previsao_id: number;
  estado: 'publicada' | 'substituida' | 'retirada';
  justificativa: string;
  agente_nome: string;
  publicada_em: string;
  valida_ate: string;
  encerrada_em: string | null;
  encerrada_por: string | null;
  motivo_encerramento: string | null;
};
export const getPublicacoes = () => pedir<Publicacao[]>('/publicacoes');
export const publicarMapa = (entrada: {
  previsao_id: number;
  justificativa: string;
  validade_horas: number;
  aceitar_antiga: boolean;
}) => enviar<Publicacao>('/publicacoes', { ...entrada, confirmar: true });
export const retirarMapa = (id: number, motivo: string, encerrar_avisos: boolean) =>
  enviar<Publicacao>(`/publicacoes/${id}/retirar`, { motivo, encerrar_avisos });
