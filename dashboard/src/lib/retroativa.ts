import type { LinhaCheia, MedidaRetro, PrazoRetro } from '../services/aprendizado';

/* Leitura da validação retroativa: o que o modelo teria previsto, comparado com a régua. */

export type Versao = 'ativo' | 'candidato';
export type PontoCheia = { t: number; medido: number; previsto: number; baixo: number; alto: number };

const COLUNA: Record<Versao, number> = { ativo: 2, candidato: 5 };

export const pontos = (linhas: LinhaCheia[], versao: Versao): PontoCheia[] =>
  linhas.map((l) => {
    const i = COLUNA[versao];
    return { t: Date.parse(l[0]), medido: l[1], previsto: l[i] as number, baixo: l[i + 1] as number, alto: l[i + 2] as number };
  });

const inteiro = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });

/** Com poucas comparações, uma porcentagem engana: a tela diz que a amostra é pequena. */
export const cobertura = (v: number | null | undefined, n: number, minimo: number): string =>
  n < minimo ? 'amostra pequena' : v === null || v === undefined ? '—' : `${inteiro.format(v * 100)}%`;

/** "12% menos", "8% mais" ou "igual", contra outra medida de erro. */
export function contra(erro: number | null, referencia: number | null): string {
  if (erro === null || !referencia) return '—';
  const d = Math.round(100 * (erro / referencia - 1));
  return d === 0 ? 'igual' : `${inteiro.format(Math.abs(d))}% ${d < 0 ? 'menos' : 'mais'}`;
}

/** Em quantos prazos esta versão errou menos que repetir a leitura atual. */
export const ganhaEm = (prazos: PrazoRetro[], versao: Versao, campo: 'erro_cm' | 'erro_alto_cm' = 'erro_cm'): number[] =>
  prazos.filter((p) => {
    const [a, b] = [(p[versao] as MedidaRetro)[campo], p.persistencia[campo]];
    return a !== null && b !== null && a < b;
  }).map((p) => p.h);
