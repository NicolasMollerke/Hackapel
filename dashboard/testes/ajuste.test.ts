import assert from 'node:assert/strict';
import { test } from 'node:test';

import { formatoAntigo, motivoSemAjuste } from '../src/lib/ajuste.ts';

const pode = { ajuste: { disponivel: true, motivo: null } };
const naoPode = { ajuste: { disponivel: false, motivo: 'Este servidor não calcula ajustes: use a central local' } };

test('ajustar só fica ativo quando é possível, com o motivo certo', () => {
  assert.equal(motivoSemAjuste({ referencia: 'eclusa', cenario: 'D' }, pode), null);
  assert.match(motivoSemAjuste({ referencia: null, cenario: 'D' }, pode)!, /rodada antiga/);
  assert.match(motivoSemAjuste({ referencia: 'eclusa', cenario: 'G' }, pode)!, /escolha A a F/);
  assert.match(motivoSemAjuste({ referencia: 'eclusa', cenario: 'D' }, naoPode)!, /central local/);
});

test('rodada sem régua é do formato antigo; tentativa com erro não', () => {
  assert.equal(formatoAntigo({ status: 'sucesso', referencia: null }), true);
  assert.equal(formatoAntigo({ status: 'sucesso', referencia: 'eclusa' }), false);
  assert.equal(formatoAntigo({ status: 'erro', referencia: null }), false);
});
