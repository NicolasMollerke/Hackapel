// Modo acessível: quando liga, o que diz e os limites de tamanho.
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { test } from 'node:test';

import { depoisDoSocorro, haQuanto, lerEscolha, modoAtivo, situacaoSimples, textoFalado } from '../src/lib/acessivel.ts';

const ler = (a: string) => readFileSync(new URL(`../src/${a}`, import.meta.url), 'utf8');
const comum = { escalaFonte: 1, negrito: false, leitorDeTela: false };
const base = { avisos: 'pronto', antigos: false, local: 'ok', acao: null, noMapa: false, avisosEmPelotas: 0 } as const;

test('liga sozinho com fonte grande, negrito ou leitor de tela, e a escolha da pessoa vence', () => {
  assert.equal(modoAtivo(null, comum), false);
  assert.equal(modoAtivo(null, { ...comum, escalaFonte: 1.3 }), true);
  assert.equal(modoAtivo(null, { ...comum, negrito: true }), true);
  assert.equal(modoAtivo(null, { ...comum, leitorDeTela: true }), true);
  assert.equal(modoAtivo('desligado', { ...comum, leitorDeTela: true }), false);
  assert.equal(modoAtivo('ligado', comum), true);
  assert.equal(lerEscolha('lixo'), null);
});

test('"sem risco" só com resposta nova e o lugar conhecido', () => {
  assert.equal(situacaoSimples(base).titulo, 'SEM RISCO');
  for (const extra of [{ avisos: 'sem-conexao' }, { avisos: 'servidor' }, { avisos: 'carregando' }, { antigos: true }, { local: 'sem-permissao' }, { local: 'buscando' }, { local: 'fora' }, { noMapa: true }, { acao: 'atencao' }]) {
    assert.notEqual(situacaoSimples({ ...base, ...extra } as never).nivel, 'sem_risco', JSON.stringify(extra));
  }
});

test('só um aviso manda sair; o mapa sozinho pede atenção', () => {
  assert.equal(situacaoSimples({ ...base, acao: 'evacuar' }).titulo, 'SAIA AGORA');
  assert.equal(situacaoSimples({ ...base, acao: 'evacuar', antigos: true }).titulo, 'SAIA AGORA'); // aviso salvo e ainda válido
  assert.equal(situacaoSimples({ ...base, acao: 'preparar_saida' }).titulo, 'ATENÇÃO');
  assert.equal(situacaoSimples({ ...base, noMapa: true }).titulo, 'ATENÇÃO');
});

test('horários como se fala', () => {
  const agora = new Date('2026-12-13T12:00:00Z');
  const ha = (min: number) => haQuanto(new Date(agora.getTime() - min * 60_000), agora);
  assert.deepEqual([0, 1, 10, 60, 180, 1440, 5000].map(ha), ['agora há pouco', 'há 1 minuto', 'há 10 minutos', 'há 1 hora', 'há 3 horas', 'há 1 dia', 'há 3 dias']);
});

test('depois do SOS, diz o que aconteceu e nunca promete equipe', () => {
  assert.equal(depoisDoSocorro('pendente', 1).chegou, false);
  assert.match(depoisDoSocorro('recebida', 3).frase, /3 vezes: continua sendo o mesmo pedido/);
  for (const e of ['pendente', 'recusado', 'recebida', 'em_atendimento', 'atendida', 'encerrada'] as const) {
    const { titulo, frase } = depoisDoSocorro(e, 1);
    assert.doesNotMatch(`${titulo} ${frase}`, /equipe está|a caminho|Defesa Civil foi/i);
  }
  assert.match(textoFalado(situacaoSimples(base), 'Centro', 'há 2 minutos'), /^Sua região: Centro\. Sem risco\. .*1 9 9\. Atualizado há 2 minutos\.$/);
});

test('sem siglas nem termos técnicos nas telas do modo acessível', () => {
  const textos = [ler('lib/acessivel.ts'), ...readdirSync(new URL('../src/components/acessivel', import.meta.url)).map((a) => ler(`components/acessivel/${a}`))].join('\n');
  assert.doesNotMatch(textos.replace(/\/\/.*|\/\*[\s\S]*?\*\//g, ''), /(?<!\.)\b(P50|P95|offline|servidor respondeu|cota|régua|microrregião|cenário|MARÉ)\b/);
});

test('área de toque de 56 px ou mais em todo botão', () => {
  for (const a of readdirSync(new URL('../src', import.meta.url), { recursive: true }) as string[]) {
    if (a.endsWith('.tsx')) assert.doesNotMatch(ler(a), /min-h-12|min-h-\[52px\]|\bh-12 w-12\b/, a);
  }
});
