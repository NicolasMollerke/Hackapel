import type { CodigoCenario, Referencia } from '../services/api';
import type { HorizonteRodada, Rodada } from '../services/central';

/* As frases da tela Validar previsões. Só transforma os números da rodada em texto: nenhum cálculo de risco novo. */

export type Classe = 'normal' | 'atencao' | 'alerta' | 'emergencia';
export const NOME_CLASSE: Record<Classe, string> = { normal: 'Normal', atencao: 'Atenção', alerta: 'Alerta', emergencia: 'Emergência' };

/** Pico de maio de 2024 em cada régua, o mesmo de REGUA_PICO em backend/ML/v2/src/mapa.py. */
export const PICO_2024: Record<Referencia, number> = { porto: 3.12, eclusa: 3.03, laranjal: 2.88 };
/** Cota de atenção do modelo (ATENCAO em backend/ML/v2/src/prever.py), para rodadas que não a trazem. */
export const COTA_ATENCAO = 2.1;

/**
 * Pelas duas cotas que o sistema já usa, com a medição e os próximos 3 dias:
 * emergência se o nível medido ou provável chega ao pico de 2024; alerta se passa da cota de atenção;
 * atenção se só o limite alto da faixa passa dela; normal nos outros casos.
 */
export function classificar(medido: number | null, horizontes: HorizonteRodada[], referencia: Referencia | null, cota: number | null): Classe {
  const perto = horizontes.filter((h) => h.horizonte_horas <= 72);
  const provavel = Math.max(medido ?? -99, ...perto.map((h) => h.nivel.p50 ?? -99));
  const limite = Math.max(provavel, ...perto.map((h) => h.nivel.p95 ?? -99));
  const atencao = cota ?? COTA_ATENCAO;
  if (provavel >= PICO_2024[referencia ?? 'porto']) return 'emergencia';
  if (provavel >= atencao) return 'alerta';
  return limite >= atencao ? 'atencao' : 'normal';
}

/** As notas do modelo falam em "persistência": aqui, em palavras. */
export const semJargao = (texto: string) => texto.replace(/a persistência/g, 'repetir o nível atual').replace(/à persistência/g, 'a repetir o nível atual').replace(/persistência/g, 'repetir o nível atual');

const inteiro = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });

/** "cerca de 170 casas": dois algarismos bastam, porque o número é uma estimativa. Abaixo de 10, só "menos de 10". */
export function casas(n: number | null): string {
  if (n === null) return 'número não calculado';
  if (n < 1) return 'nenhuma casa em risco';
  if (n < 10) return 'menos de 10 casas';
  const passo = 10 ** Math.max(0, Math.floor(Math.log10(n)) - 1);
  return `cerca de ${inteiro.format(Math.round(n / passo) * passo)} casas`;
}

export const emBairros = (n: number | null) => (n ? ` em ${n} ${n === 1 ? 'bairro' : 'bairros'}` : '');

/** Domicílios do valor provável; em G, que não tem valor central, o limite alto. */
export const domicilios = (h: HorizonteRodada, c: CodigoCenario): number | null => {
  const d = h.cenarios[c]?.domicilios;
  return d ? (c === 'G' ? d.p95 : d.p50) : null;
};

/**
 * F (dique falha E bombas param, com a chuva prevista) pode atingir bem mais casas que D. Só então D deixa de ser o
 * pior caso e a tela mostra os dois.
 */
export function piorQueD(h: HorizonteRodada): number | null {
  const [d, f] = [domicilios(h, 'D'), domicilios(h, 'F')];
  return d !== null && f !== null && f >= 10 && f > d * 1.2 ? f : null;
}

/** O prazo com mais casas nos próximos 3 dias, para a frase do topo. */
export function pior(horizontes: HorizonteRodada[], c: CodigoCenario): { h: HorizonteRodada; casas: number } | null {
  let achado: { h: HorizonteRodada; casas: number } | null = null;
  for (const h of horizontes) {
    const n = domicilios(h, c);
    if (h.horizonte_horas <= 72 && n !== null && (!achado || n > achado.casas)) achado = { h, casas: n };
  }
  return achado;
}

/** Cenários que a rodada calculou, na ordem A a G: coluna vazia não aparece. */
export const cenariosDaRodada = (r: Pick<Rodada, 'horizontes'>): CodigoCenario[] =>
  (['A', 'B', 'C', 'D', 'E', 'F', 'G'] as const).filter((c) => r.horizontes.some((h) => h.cenarios[c]));

export const aguardandoDecisao = (r: Pick<Rodada, 'horizontes'>): number =>
  r.horizontes.reduce((s, h) => s + Object.entries(h.cenarios).filter(([c, p]) => c !== 'G' && p.status === 'pendente').length, 0);

const PRAZO: Record<number, string> = { 0: 'Agora', 24: 'Amanhã', 48: 'Em 2 dias', 72: 'Em 3 dias', 168: 'Em 7 dias' };
export const nomePrazo = (h: number) => PRAZO[h] ?? `Em ${h} ${h === 1 ? 'hora' : 'horas'}`;
export const PRAZOS_PRINCIPAIS = [0, 24, 48, 72];

const ACENTOS: Record<string, string> = {
  Sao: 'São', Goncalo: 'Gonçalo', Fatima: 'Fátima', Ii: 'II', Iii: 'III', Tres: 'Três', Joao: 'João', Colonia: 'Colônia', Simoes: 'Simões', Getulio: 'Getúlio',
  Barbara: 'Bárbara', Lindoia: 'Lindóia', Sitio: 'Sítio', Nucleo: 'Núcleo', Pilao: 'Pilão', Pascoa: 'Páscoa', Da: 'da', De: 'de', Do: 'do', Das: 'das', Dos: 'dos',
};
/** O cadastro grava os bairros sem acento ("Navegantes Ii"). */
export const nomeBairro = (nome: string) => nome.split(' ').map((p) => ACENTOS[p] ?? p).join(' ');
