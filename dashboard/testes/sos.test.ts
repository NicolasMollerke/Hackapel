// Fase 9: SOS agrupado aparece com os toques e as marcas, para uma pessoa conferir.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { NOME_MARCA, resumoToques } from '../src/lib/sos.ts';

const o = (toques: number, troca: object = {}) =>
  ({ toques, criada_em: '2026-12-13T12:00:00Z', ultima_em: '2026-12-13T12:09:00Z', marcas: [], ...troca }) as never;

test('um toque não ganha resumo; vários mostram quantos, o primeiro e o último', () => {
  assert.equal(resumoToques(o(1)), null);
  assert.match(resumoToques(o(10))!, /^10 toques · primeiro \d\d\/\d\d \d\d:\d\d · último \d\d\/\d\d \d\d:\d\d$/);
});

test('toda marca do servidor tem nome', () => {
  for (const m of ['agrupado', 'acima_do_limite', 'fora_da_regiao', 'relogio_do_aparelho']) assert.ok(NOME_MARCA[m], m);
});
