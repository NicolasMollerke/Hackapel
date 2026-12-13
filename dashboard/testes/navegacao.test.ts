// O menu, o endereço (#hash) e as telas precisam combinar. Rodar com `npm test`.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { GRUPOS, ITENS_MENU, TELAS } from '../src/lib/telas.ts';

const ler = (arquivo: string) => readFileSync(new URL(`../src/${arquivo}`, import.meta.url), 'utf8');

test('cada item do menu abre uma tela', () => {
  const app = ler('App.tsx');
  for (const tela of TELAS) if (tela !== 'visao-geral') assert.ok(app.includes(`case '${tela}':`), tela);
  assert.equal(new Set(TELAS).size, TELAS.length);
  for (const grupo of GRUPOS) assert.ok(ITENS_MENU.some((i) => i.grupo === grupo), `grupo vazio: ${grupo}`);
});

test('endereços já publicados continuam valendo', () => {
  for (const tela of ['visao-geral', 'mapa-de-risco', 'regua-do-canal', 'tempo-severo', 'validar-previsoes', 'avisos-publicados']) {
    assert.ok((TELAS as string[]).includes(tela), tela);
  }
});

test('links internos apontam para telas que existem', () => {
  for (const a of ['telas/VisaoGeral.tsx', 'components/CartaoPendentes.tsx', 'components/CartaoOperacoes.tsx', 'components/FilaValidacao.tsx', 'components/CartaoRegua.tsx']) {
    for (const [, alvo] of ler(a).matchAll(/href="#([a-z-]+)"/g)) assert.ok((TELAS as string[]).includes(alvo), `${a}: #${alvo}`);
  }
});

test('um motor de mapa só, carregado sob demanda', () => {
  const pacote = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8'));
  assert.ok(pacote.dependencies['maplibre-gl'] && !pacote.dependencies.leaflet);
  for (const a of ['App.tsx', 'components/Mapa.tsx', 'lib/geo.ts']) assert.doesNotMatch(ler(a), /^import (?!type)[^\n]*maplibre-gl/m, a);
});
