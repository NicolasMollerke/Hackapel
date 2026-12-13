import type { FeatureCollection, MultiPolygon, Point, Polygon } from 'geojson';

import type { AreasImpacto } from './central';
import { pedir, type CodigoCenario, type Leitura, type Referencia } from './api';

/* Monitoramento: diques, régua e camadas do mapa. Tipos: backend/app/schemas/monitoramento.py. */

const enviar = <T>(caminho: string, corpo: unknown) =>
  pedir<T>(caminho, { method: 'POST', body: JSON.stringify(corpo) });

// ---- Diques
export type EstadoDique = 'operando' | 'parcial' | 'excedida' | 'falha_informada' | 'desconhecido';
export type RegistroDique = {
  id: number;
  diques: EstadoDique;
  bombas_fracao: number | null;
  fonte: string;
  registrado_em: string;
  validade_h: number;
  observacoes: string | null;
  simulado: boolean;
  agente_nome: string;
  criado_em: string;
};
export type Diques = {
  vigente: {
    diques: EstadoDique;
    cenario: CodigoCenario;
    bombas_fracao_disponivel: number | null;
    fonte: string | null;
    registrado_em: string | null;
    avisos: string[];
    registro_id: number | null;
  };
  historico: RegistroDique[];
};
export const getDiques = () => pedir<Diques>('/diques');
export const informarDiques = (
  entrada: Pick<RegistroDique, 'diques' | 'bombas_fracao' | 'fonte' | 'registrado_em' | 'validade_h' | 'observacoes' | 'simulado'>,
) => enviar<RegistroDique>('/diques', entrada);

// ---- Régua
export type Variacoes = {
  referencia: Referencia;
  ultima: Leitura | null;
  variacoes: { horas: number; medido_em: string | null; variacao_m: number | null }[];
};
export const getVariacoes = (r: Referencia) => pedir<Variacoes>(`/regua/variacoes?referencia=${r}`);

export type ParPrevisto = {
  execucao_id: number;
  versao_modelo: string | null;
  emitida_em: string;
  horizonte_horas: number;
  alvo_em: string;
  p05: number;
  p50: number;
  p95: number;
  nivel_na_emissao: number | null;
  observado_m: number | null;
  erro_m: number | null;
  dentro_da_faixa: boolean | null;
};
export const getComparacao = (r: Referencia) => pedir<ParPrevisto[]>(`/regua/comparacao?referencia=${r}`);
export const marcarSuspeita = (id: number, motivo: string) => enviar<Leitura>(`/leituras/${id}/suspeita`, { motivo });

// ---- Camadas do mapa
export type Observado = { nome: string; nota: string; area_km2: number; geometry: Polygon | MultiPolygon };
export type PontoInfra = { nome: string; tipo: string; lon: number; lat: number; fonte: string };
export type Camadas = { observado_2024: Record<string, Observado>; resolucao_m: number; infraestrutura: PontoInfra[] };
export const getCamadas = () => pedir<Camadas>('/camadas');

export type PropsMicrorregiao = { id: number; codigo: string; nome: string; macrorregiao: string };
export type MicrorregioesGeo = FeatureCollection<Polygon | MultiPolygon, PropsMicrorregiao>;
export const getMicrorregioesGeo = () => pedir<MicrorregioesGeo>('/microrregioes/geojson');

export type FaixaNivel = { nivel_m: number; domicilios: number; areas: AreasImpacto };
/** A mancha nos níveis P05, P50 e P95, no mesmo cenário. A primeira vez calcula e demora alguns segundos. */
export const getFaixas = (id: number) => pedir<Record<'p05' | 'p50' | 'p95', FaixaNivel>>(`/previsoes/${id}/faixas`);
export type Suscetibilidade = FeatureCollection<Polygon, { suscetibilidade: number; imoveis: number }>;
export const getSuscetibilidade = () => pedir<Suscetibilidade>('/suscetibilidade/geojson');

export type Pontos<P> = FeatureCollection<Point, P>;
