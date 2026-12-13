import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { cobertura, contra, ganhaEm, pontos } from '../src/lib/retroativa.ts';

const tela = readFileSync(new URL('../src/telas/Aprendizado.tsx', import.meta.url), 'utf8');
const dados = JSON.parse(readFileSync(new URL('../../backend/ML/v2/resultados/retroativa.json', import.meta.url), 'utf8'));

test('com menos de 30 comparações, a tela não mostra porcentagem', () => {
  assert.equal(cobertura(1, 29, 30), 'amostra pequena');
  assert.equal(cobertura(0.914, 30, 30), '91%');
  assert.equal(cobertura(null, 30, 30), '—');
});

test('erro contra uma referência, em palavras', () => {
  assert.equal(contra(8, 10), '20% menos');
  assert.equal(contra(11, 10), '10% mais');
  assert.equal(contra(10, 10), 'igual');
  assert.equal(contra(null, 10), '—');
});

test('cada modelo lê as suas colunas da série da cheia', () => {
  const l = ['2026-09-01T06:00:00-03:00', 2, 1.9, 1.7, 2.1, 2.05, 1.8, 2.3] as never;
  assert.deepEqual(pontos([l], 'ativo')[0], { t: Date.parse('2026-09-01T06:00:00-03:00'), medido: 2, previsto: 1.9, baixo: 1.7, alto: 2.1 });
  assert.equal(pontos([l], 'candidato')[0].alto, 2.3);
});

test('prazos em que o modelo ganha de repetir a leitura', () => {
  const p = (h: number, a: number, r: number) => ({ h, ativo: { erro_cm: a }, persistencia: { erro_cm: r } }) as never;
  assert.deepEqual(ganhaEm([p(1, 2, 1), p(24, 5, 8)], 'ativo'), [24]);
});

test('operação e validação retroativa aparecem separadas, com os nomes combinados', () => {
  assert.match(tela, /Em operação \(previsões gravadas antes do fato\)/);
  assert.match(tela, /d\.retroativa && <ValidacaoRetroativa/);
});

test('o resultado publicado tem as duas cheias, com a faixa, e se declara retroativo', () => {
  assert.equal(dados.origem, 'retroativa');
  assert.deepEqual(dados.series.map((s: { id: string }) => s.id), ['2024', '2026']);
  for (const s of dados.series) for (const linhas of Object.values(s.prazos) as number[][][]) {
    assert.ok(linhas.length > 30);
    assert.ok(linhas.every((l) => l.length === 8 && l[3] <= l[2] && l[2] <= l[4] && l[6] <= l[5] && l[5] <= l[7]));
  }
});
