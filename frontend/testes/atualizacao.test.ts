// Fase 9: atualização automática sem consultas repetidas em paralelo e sem todos os aparelhos no mesmo compasso.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { comVariacao, unicoEmCurso } from '../src/lib/atualizacao.ts';

test('a mesma consulta em curso é reaproveitada', async () => {
  let chamadas = 0;
  const unico = unicoEmCurso();
  const buscar = () => unico('/publico/abrigos', async () => { chamadas++; await new Promise((f) => setTimeout(f, 5)); return chamadas; });
  const resultados = await Promise.all([buscar(), buscar(), buscar()]);
  assert.deepEqual(resultados, [1, 1, 1]);
  assert.equal(await buscar(), 2); // terminada, a próxima é nova
});

test('erro não fica preso: a próxima consulta tenta de novo', async () => {
  const unico = unicoEmCurso();
  await assert.rejects(unico('/x', async () => { throw new Error('rede'); }));
  assert.equal(await unico('/x', async () => 7), 7);
});

test('intervalo com variação de ±20%', () => {
  assert.equal(comVariacao(60_000, () => 0), 48_000);
  assert.equal(comVariacao(60_000, () => 1), 72_000);
  assert.equal(comVariacao(60_000, () => 0.5), 60_000);
});
