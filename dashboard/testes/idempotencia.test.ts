// Fase 9: clique duplo e envio repetido na central não gravam duas vezes.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { criarControle } from '../src/lib/idempotencia.ts';

function montar() {
  const chaves: (string | null)[] = [];
  let falhar = false;
  let relogio = 0;
  const controlar = criarControle(() => relogio);
  const enviar = (metodo: string, corpo = '{"variacao":3}') =>
    controlar(metodo, '/abrigos/1/ocupacao', corpo, async (chave) => {
      chaves.push(chave);
      await new Promise((f) => setTimeout(f, 5));
      if (falhar) throw new Error('rede');
      return chaves.length;
    });
  return { chaves, enviar, falhar: (v: boolean) => (falhar = v), passar: (ms: number) => (relogio += ms) };
}

test('clique duplo: o segundo envio igual usa o que já está em curso', async () => {
  const { chaves, enviar } = montar();
  const [a, b] = await Promise.all([enviar('POST'), enviar('POST')]);
  assert.equal(a, b);
  assert.equal(chaves.length, 1);
});

test('depois de uma falha, repetir o mesmo envio manda a mesma chave', async () => {
  const { chaves, enviar, falhar } = montar();
  falhar(true);
  await assert.rejects(enviar('POST'));
  falhar(false);
  await enviar('POST');
  assert.equal(chaves.length, 2);
  assert.equal(chaves[0], chaves[1]);
});

test('depois de dar certo, a mesma ação de novo é outra gravação (chave nova)', async () => {
  const { chaves, enviar } = montar();
  await enviar('POST');
  await enviar('POST');
  assert.notEqual(chaves[0], chaves[1]);
});

test('conteúdo diferente, chave diferente; leitura não leva chave', async () => {
  const { chaves, enviar, falhar, passar } = montar();
  falhar(true);
  await assert.rejects(enviar('POST', '{"variacao":3}'));
  await assert.rejects(enviar('POST', '{"variacao":4}'));
  assert.notEqual(chaves[0], chaves[1]);
  passar(60 * 60_000); // a chave guardada vence: depois de muito tempo, é outra ação
  await assert.rejects(enviar('POST', '{"variacao":3}'));
  assert.notEqual(chaves[0], chaves[2]);
  falhar(false);
  await enviar('GET');
  assert.equal(chaves.at(-1), null);
});
