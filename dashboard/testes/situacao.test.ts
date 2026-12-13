// As frases da tela Validar previsões. Números da rodada de 12/12 às 22:46 (formato antigo).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { aguardandoDecisao, casas, cenariosDaRodada, classificar, domicilios, emBairros, nomeBairro, nomePrazo, pior, piorQueD } from '../src/lib/situacao.ts';

const cen = (p50: number | null, p95 = p50, status = 'pendente') => ({ previsao_id: 1, nome: '', status, domicilios: { p05: 0, p50, p95 }, esperado: null, derivada_id: null });
const h = (horas: number, p50: number, p95: number, cenarios = {}) =>
  ({ horizonte_horas: horas, alvo_em: null, nivel: { p05: p50 - 0.2, p50, p95 }, prob_atencao: null, chuva_24h_mm: null, confiabilidade: null, cobertura_em_cheia: null, cenarios }) as never;

test('classificação pelas cotas do sistema', () => {
  assert.equal(classificar(1.04, [h(24, 1.09, 1.31)], 'eclusa', 2.1), 'normal');
  assert.equal(classificar(1.9, [h(24, 2.0, 2.3)], 'eclusa', 2.1), 'atencao');
  assert.equal(classificar(1.9, [h(24, 2.15, 2.4)], 'eclusa', 2.1), 'alerta');
  assert.equal(classificar(2.2, [], 'eclusa', null), 'alerta');
  assert.equal(classificar(3.05, [], 'eclusa', 2.1), 'emergencia');
  assert.equal(classificar(3.05, [], 'porto', 2.1), 'alerta');
  // O prazo de 7 dias tem confiança baixa: sozinho não muda a classificação.
  assert.equal(classificar(1.0, [h(168, 1.5, 2.6)], 'eclusa', 2.1), 'normal');
});

test('números arredondados e em palavras', () => {
  assert.equal(casas(0), 'nenhuma casa em risco');
  assert.equal(casas(1), 'menos de 10 casas');
  assert.equal(casas(160), 'cerca de 160 casas');
  assert.equal(casas(184), 'cerca de 180 casas');
  assert.equal(casas(10680), 'cerca de 11.000 casas');
  assert.equal(casas(null), 'número não calculado');
  assert.equal(emBairros(9), ' em 9 bairros');
  assert.equal(emBairros(1), ' em 1 bairro');
  assert.equal(emBairros(null), '');
});

test('só cenários com previsão, e G fora da contagem de decisões', () => {
  const r = { horizontes: [h(0, 1, 1, { A: cen(0), D: cen(160) }), h(24, 1, 1, { A: cen(1, 7, 'aprovada'), D: cen(184), G: cen(null, 375) })] };
  assert.deepEqual(cenariosDaRodada(r), ['A', 'D', 'G']);
  assert.equal(aguardandoDecisao(r), 3);
  assert.equal(pior(r.horizontes, 'D')?.casas, 184);
  assert.equal(domicilios(r.horizontes[1], 'G'), 375);
  assert.equal(pior(r.horizontes, 'B'), null);
});

test('D só é o pior caso quando F não atinge bem mais casas', () => {
  assert.equal(piorQueD(h(24, 1, 1, { D: cen(133), F: cen(1584) })), 1584);
  assert.equal(piorQueD(h(0, 1, 1, { D: cen(110), F: cen(108) })), null);
  assert.equal(piorQueD(h(0, 1, 1, { D: cen(160) })), null);
});

test('prazos e bairros em linguagem comum', () => {
  assert.deepEqual([0, 24, 48, 72, 168, 1, 6].map(nomePrazo), ['Agora', 'Amanhã', 'Em 2 dias', 'Em 3 dias', 'Em 7 dias', 'Em 1 hora', 'Em 6 horas']);
  assert.equal(nomeBairro('Navegantes Iii'), 'Navegantes III');
  assert.equal(nomeBairro('Sao Goncalo'), 'São Gonçalo');
});

test('"casa" nunca é nome de célula da tabela', () => {
  for (const a of ['telas/ValidarPrevisoes.tsx', 'components/TabelaTecnica.tsx', 'components/CartaoPrazo.tsx']) {
    assert.doesNotMatch(readFileSync(new URL(`../src/${a}`, import.meta.url), 'utf8'), /cada casa é/i, a);
  }
});
