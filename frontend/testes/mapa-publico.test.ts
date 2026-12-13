// node --test "testes/*.test.ts"  (Node 22.18+ ou 24+; não precisa de node_modules)
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { avisosEmVigor, geometriaValida, lerSalvo, resolver, type MapaSalvo } from '../src/lib/mapa-publico.ts';

const AGORA = new Date('2026-12-13T12:00:00Z');
const MODELO = 'MARÉ v2';
const publicacao = {
  id: 3, previsao_id: 40, versao_modelo: 'MARÉ v2.0 (experimental)', cenario: 'D', nome_cenario: 'Hipótese de falha',
  horizonte_horas: 48, emitida_em: '2026-12-13T00:22:00Z', alvo_em: '2026-12-15T00:00:00Z', referencia: 'eclusa',
  nivel_m: '1.032', nivel_min_m: '0.831', nivel_max_m: '1.269', domicilios: 158,
  publicada_em: '2026-12-13T10:00:00Z', valida_ate: '2026-12-14T10:00:00Z',
} as const;
const areas = {
  type: 'FeatureCollection',
  features: [{
    type: 'Feature', properties: { area_id: 1, previsao_id: 40, acao: 'atencao' },
    geometry: { type: 'Polygon', coordinates: [[[-52.3, -31.8], [-52.2, -31.8], [-52.2, -31.7], [-52.3, -31.8]]] },
  }],
} as any;
const salvo: MapaSalvo = { esquema: 3, publicacao: publicacao as any, areas, salvoEm: '2026-12-13T11:00:00Z' };
const ler = (troca: object) => lerSalvo(JSON.stringify({ ...salvo, ...troca }), AGORA, MODELO);

test('cache válido volta inteiro', () => assert.equal(ler({})?.publicacao.id, 3));

test('cache vencido, de outro modelo, formato antigo ou cenário G não é usado', () => {
  const com = (p: object) => ler({ publicacao: { ...publicacao, ...p } });
  assert.equal(com({ valida_ate: '2026-12-13T11:59:00Z' }), null);
  assert.equal(com({ versao_modelo: 'MARÉ modelo 1.2' }), null);
  assert.equal(com({ cenario: 'G' }), null);
  assert.equal(com({ horizonte_horas: 5 }), null);
  assert.equal(ler({ esquema: 2 }), null);
  assert.equal(lerSalvo(JSON.stringify({ previsao: { id: 1 }, areas, validada: false, salvoEm: '2026-12-13' }), AGORA, MODELO), null);
  assert.equal(lerSalvo('{quebrado', AGORA, MODELO), null);
});

test('geometria incompleta é recusada', () => {
  assert.ok(geometriaValida(areas));
  assert.ok(geometriaValida({ type: 'FeatureCollection', features: [] })); // publicado sem área alagada
  assert.ok(!geometriaValida(null));
  assert.ok(!geometriaValida({ ...areas, features: [{ ...areas.features[0], geometry: { type: 'Polygon', coordinates: [[[1, 2]]] } }] }));
});

test('sem publicação confirmada pelo servidor apaga o mapa salvo', () => {
  const r = resolver({ estado: 'sem_publicacao', motivo: 'retirada', consultado_em: '', publicacao: null, areas: null }, salvo, AGORA);
  assert.deepEqual([r.estado.tipo, r.cache], ['sem-publicacao', 'apagar']);
});

test('sem conexão e erro do servidor usam o salvo, com motivos diferentes', () => {
  for (const causa of ['sem-conexao', 'servidor'] as const) {
    const r = resolver(causa, salvo, AGORA);
    assert.ok(r.estado.tipo === 'pronto' && r.estado.offline === causa && r.cache === 'manter');
    assert.deepEqual(resolver(causa, null, AGORA).estado, { tipo: 'erro', causa });
  }
});

test('geometria ruim só reaproveita o salvo da mesma publicação', () => {
  const resposta = (id: number) => ({ estado: 'vigente', motivo: null, consultado_em: '', publicacao: { ...publicacao, id }, areas: null }) as any;
  assert.equal(resolver(resposta(3), salvo, AGORA).estado.tipo, 'pronto');
  assert.deepEqual(resolver(resposta(4), salvo, AGORA).estado, { tipo: 'erro', causa: 'geometria' });
});

test('resposta boa vira tela e cache', () => {
  const r = resolver({ estado: 'vigente', motivo: null, consultado_em: '', publicacao: publicacao as any, areas }, null, AGORA);
  assert.ok(r.estado.tipo === 'pronto' && r.estado.offline === null);
  assert.equal(lerSalvo(JSON.stringify(r.cache), AGORA, MODELO)?.publicacao.id, 3);
});

test('avisos salvos vencidos saem da lista', () => {
  const a = (id: number, expira_em: string | null, encerrado = false) => ({ id, expira_em, encerrado });
  const lista = [a(1, '2026-12-13T11:00:00Z'), a(2, '2026-12-13T13:00:00Z'), a(3, null), a(4, null, true)];
  assert.deepEqual(avisosEmVigor(lista, AGORA).map((x) => x.id), [2, 3]);
});
