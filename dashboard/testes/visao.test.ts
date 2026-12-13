import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { test } from 'node:test';

import { avisosAVencer } from '../src/lib/avisos.ts';

const raiz = new URL('../src/', import.meta.url);
const ler = (a: string) => readFileSync(new URL(a, raiz), 'utf8');

test('o que precisa de alguém vem antes dos gráficos na Visão geral', () => {
  const t = ler('telas/VisaoGeral.tsx');
  const [pede, grafico] = [t.indexOf('<PrecisaDeVoce'), t.indexOf('<GraficoNivel')];
  assert.ok(pede > 0 && pede < grafico);
});

test('fonte monoespaçada só em comandos e endereços, nunca em números', () => {
  for (const a of readdirSync(raiz, { recursive: true }) as string[]) {
    if (/\.tsx?$/.test(a) && !a.endsWith('Estados.tsx')) assert.doesNotMatch(ler(a), /font-mono/, a);
  }
});

test('avisos a vencer: só os que estão no app e acabam nas próximas 6 h, o primeiro antes', () => {
  const agora = Date.parse('2026-12-13T12:00:00Z');
  const aviso = (id: number, h: number | null, extra = {}) =>
    ({ id, rascunho: false, encerrado: false, expira_em: h === null ? null : new Date(agora + h * 3_600_000).toISOString(), ...extra }) as never;
  const lista = [aviso(1, 5), aviso(2, 1), aviso(3, 7), aviso(4, -1), aviso(5, null), aviso(6, 2, { rascunho: true }), aviso(7, 2, { encerrado: true })];
  assert.deepEqual(avisosAVencer(lista, agora).map((a) => a.id), [2, 1]);
});
