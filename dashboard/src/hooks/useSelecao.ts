import { useSyncExternalStore } from 'react';

import { CENARIOS } from '../lib/cenarios';
import type { CodigoCenario } from '../services/api';

/** Rodada, horizonte e cenário escolhidos: os mesmos em todas as telas e no endereço da página. */
export type Selecao = { rodada: number | null; horas: number; cenario: CodigoCenario };

function doEndereco(): Selecao {
  const q = new URLSearchParams(window.location.hash.split('?')[1] ?? '');
  const c = q.get('c') as CodigoCenario;
  return {
    rodada: Number(q.get('rodada')) || null, // null = a mais recente
    horas: Number(q.get('h') ?? 24) || 0,
    cenario: CENARIOS.includes(c) ? c : 'D',
  };
}

let atual = doEndereco();
const ouvintes = new Set<() => void>();

export function selecionar(mudanca: Partial<Selecao>) {
  atual = { ...atual, ...mudanca };
  const q = new URLSearchParams({ h: String(atual.horas), c: atual.cenario });
  if (atual.rodada) q.set('rodada', String(atual.rodada));
  const tela = window.location.hash.split('?')[0] || '#visao-geral';
  window.history.replaceState(null, '', `${tela}?${q}`);
  ouvintes.forEach((f) => f());
}

window.addEventListener('hashchange', () => {
  if (!window.location.hash.includes('?')) return; // link do menu: mantém a seleção
  atual = doEndereco();
  ouvintes.forEach((f) => f());
});

export function useSelecao(): Selecao {
  return useSyncExternalStore(
    (f) => {
      ouvintes.add(f);
      return () => ouvintes.delete(f);
    },
    () => atual,
  );
}
