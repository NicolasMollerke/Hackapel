import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { nomeDaAcao } from '../src/lib/eventos.ts';
import { porQueNaoTreinar, tempoDoTreino } from '../src/lib/treino.ts';

const ler = (a: string) => readFileSync(new URL(`../src/${a}`, import.meta.url), 'utf8');
const LIVRE = { disponivel: true, motivo: null };

test('o botão diz por que não treina', () => {
  assert.equal(porQueNaoTreinar({ disponivel: false, motivo: 'Treino disponível só na central local' }, null), 'Treino disponível só na central local');
  assert.match(porQueNaoTreinar(LIVRE, { situacao: 'em_andamento', tipo: 'rodada' })!, /Espere/);
  assert.equal(porQueNaoTreinar(LIVRE, { situacao: 'concluida', tipo: 'rodada' }), null);
});

test('tempo estimado, sem prometer o fim quando já passou', () => {
  const inicio = '2026-12-13T12:00:00Z';
  const em = (min: number) => Date.parse(inicio) + min * 60_000;
  assert.equal(tempoDoTreino({ iniciada_em: inicio }, 480, em(3)), 'Começou há 3 min; costuma levar cerca de 8 min.');
  assert.match(tempoDoTreino({ iniciada_em: inicio }, 480, em(12)), /demorando mais que o costume/);
});

test('treinar e promover são botões separados; a troca pede confirmação e justificativa', () => {
  assert.doesNotMatch(ler('components/TreinoCandidato.tsx'), /trocarModelo/);
  const troca = ler('components/TrocarVersao.tsx');
  assert.match(troca, /Justificativa \(obrigatória\)/);
  assert.match(troca, /motivo\.trim\(\)\.length < 3/);
});

test('o cancelamento aparece em palavras no Histórico', () => {
  assert.equal(nomeDaAcao('tarefa_cancelar'), 'pediu para cancelar o treino');
});
