import assert from 'node:assert/strict';
import { test } from 'node:test';

import { distanciaKm, ordenarAbrigos, textoDistancia } from '../src/lib/abrigos.ts';
import { aEnviar, aplicar, criarFila, lerFila, novaChave, novoPedido, organizar, TEXTO_ESTADO, type Pedido } from '../src/lib/pedidos.ts';

const em = (min: number) => new Date(Date.UTC(2026, 11, 13, 12, min));
const pedido = (tipo: any, min: number, troca: Partial<Pedido> = {}): Pedido => ({ ...novoPedido({ tipo }, em(min)), ...troca });
const recibo = (p: Pedido, situacao: any = 'recebida') => ({ chave_cliente: p.envio.chave_cliente, protocolo: 7, situacao, recebida_em: '' });

test('chave aceita pela API e diferente a cada pedido', () => {
  const chaves = new Set(Array.from({ length: 500 }, () => novaChave(1)));
  assert.equal(chaves.size, 500);
  for (const c of chaves) assert.match(c, /^[A-Za-z0-9-]{16,64}$/);
});

test('falha mantém o pedido pendente com a mesma chave', () => {
  const p = pedido('socorro', 0);
  for (const falha of ['sem-conexao', 'servidor', 'desligado'] as const) {
    const depois = aplicar(p, { falha });
    assert.deepEqual([depois.estado, depois.falha, depois.tentativas, depois.envio.chave_cliente], ['pendente', falha, 1, p.envio.chave_cliente]);
  }
});

test('só a resposta do servidor sobre ESTE pedido confirma o recebimento', () => {
  const p = pedido('socorro', 0);
  assert.equal(aplicar(p, { ...recibo(p), chave_cliente: 'outra' }).estado, 'pendente');
  assert.deepEqual([aplicar(p, recibo(p)).estado, aplicar(p, recibo(p)).protocolo], ['recebida', 7]);
});

test('SOS sai na frente, e os iguais por ordem de criação', () => {
  const fila = [pedido('relato', 0), pedido('socorro', 5), pedido('ilhadas', 2), pedido('socorro', 1, { estado: 'recebida' })];
  assert.deepEqual(aEnviar(fila).map((p) => p.envio.tipo), ['ilhadas', 'socorro', 'relato']);
});

test('pendente nunca é apagado da lista', () => {
  const antigos = Array.from({ length: 3 }, (_, i) => pedido('socorro', i));
  const resolvidos = Array.from({ length: 40 }, (_, i) => pedido('relato', 10 + i, { estado: 'atendida' }));
  const fila = organizar([...antigos, ...resolvidos]);
  assert.equal(fila.filter((p) => p.estado === 'pendente').length, 3);
  assert.equal(fila.length, 23);
});

test('fila guardada volta inteira e item ruim não derruba os outros', () => {
  const p = pedido('socorro', 0);
  assert.deepEqual(lerFila(JSON.stringify([p, { lixo: 1 }, null])), [p]);
  assert.deepEqual([lerFila('{quebrado'), lerFila(null), lerFila('{}')], [[], [], []]);
});

test('nenhum texto diz que autoridades foram avisadas', () => {
  for (const { titulo, texto } of Object.values(TEXTO_ESTADO)) assert.doesNotMatch(`${titulo} ${texto}`, /(Defesa Civil|Bombeiros|autoridade)/i);
});

const abrigo = (id: number, vagas: number, lat: number | null, lon: number | null) => ({ id, nome: `A${id}`, vagas, lat, lon }) as any;

test('distância só com posição e coordenadas', () => {
  const eu = { latitude: -31.77, longitude: -52.34 };
  const lista = [abrigo(1, 0, -31.77, -52.34), abrigo(2, 5, -31.7, -52.34), abrigo(3, 5, null, null), abrigo(4, 5, -31.76, -52.34)];
  assert.deepEqual(ordenarAbrigos(lista, eu).map((a) => a.id), [4, 2, 3, 1]); // sem vaga fica por último
  assert.ok(ordenarAbrigos(lista, null).every((a) => a.distanciaKm === null));
  assert.equal(ordenarAbrigos(lista, eu).find((a) => a.id === 3)?.distanciaKm, null);
  assert.ok(Math.abs(distanciaKm(eu, { latitude: -31.76, longitude: -52.34 }) - 1.11) < 0.01);
  assert.deepEqual([textoDistancia(null), textoDistancia(0.43), textoDistancia(2.34)], [null, '450 m em linha reta', '2,3 km em linha reta']);
});

// ---- A fila inteira, com um servidor e um armazenamento de mentira

function montar(guardado: string | null = null) {
  const servidor = new Map<string, number>();
  const s = { online: true, disco: guardado, lerFalha: false, gravarFalha: false, chamadas: 0, simultaneas: 0, pico: 0, perderResposta: false };
  const dormir = () => new Promise((f) => setTimeout(f, 2));
  const fila = criarFila({
    ler: async () => { if (s.lerFalha) throw new Error('disco'); return s.disco; },
    gravar: async (t) => { if (s.gravarFalha) throw new Error('cheio'); await dormir(); s.disco = t; },
    enviar: async (e) => {
      s.chamadas++;
      s.pico = Math.max(s.pico, ++s.simultaneas);
      await dormir();
      s.simultaneas--;
      if (!s.online) return { falha: 'sem-conexao' };
      if (!servidor.has(e.chave_cliente)) servidor.set(e.chave_cliente, servidor.size + 1);
      if (s.perderResposta) return { falha: 'sem-conexao' };
      return { chave_cliente: e.chave_cliente, protocolo: servidor.get(e.chave_cliente)!, situacao: 'recebida', recebida_em: '' };
    },
    acompanhar: async (chave) => (s.online ? { chave_cliente: chave, protocolo: servidor.get(chave)!, situacao: 'em_atendimento', recebida_em: '' } : { falha: 'sem-conexao' }),
  });
  return { s, servidor, fila };
}
const assentar = () => new Promise((f) => setTimeout(f, 80));

test('offline guarda no aparelho e envia quando a rede volta, uma vez só', async () => {
  const { s, servidor, fila } = montar();
  s.online = false;
  assert.ok(await fila.criar({ tipo: 'socorro' }));
  await assentar();
  assert.equal(fila.atual()[0].estado, 'pendente');
  // O app fecha e abre de novo: a fila vem do disco.
  const depois = montar(s.disco);
  await Promise.all([depois.fila.sincronizar(), depois.fila.sincronizar(), depois.fila.sincronizar()]);
  assert.equal(depois.servidor.size, 1);
  assert.equal(depois.s.chamadas, 1);
  assert.equal(depois.fila.atual()[0].estado, 'em_atendimento');
  assert.equal(servidor.size, 0);
});

test('resposta perdida no caminho: reenvia com a mesma chave e não duplica', async () => {
  const { s, servidor, fila } = montar();
  s.perderResposta = true;
  await fila.criar({ tipo: 'socorro' });
  await assentar();
  assert.deepEqual([servidor.size, fila.atual()[0].estado], [1, 'pendente']);
  s.perderResposta = false;
  await fila.sincronizar();
  assert.deepEqual([servidor.size, fila.atual()[0].protocolo], [1, 1]);
});

test('pedido feito durante um envio também sai, e nunca há dois envios ao mesmo tempo', async () => {
  const { s, servidor, fila } = montar();
  await Promise.all([fila.criar({ tipo: 'relato' }), fila.criar({ tipo: 'socorro' }), fila.criar({ tipo: 'relato' })]);
  await assentar();
  assert.deepEqual([servidor.size, s.pico], [3, 1]);
});

test('falha ao ler o aparelho não apaga o que estava guardado nem impede o envio', async () => {
  const antigo = pedido('socorro', 0);
  const { s, servidor, fila } = montar(JSON.stringify([antigo]));
  s.lerFalha = true;
  assert.equal(await fila.criar({ tipo: 'socorro' }), false); // avisa que não guardou
  await assentar();
  assert.equal(servidor.size, 1);
  assert.equal(JSON.parse(s.disco!).length, 1);
  s.lerFalha = false;
  await fila.sincronizar();
  assert.deepEqual([servidor.size, fila.atual().length, JSON.parse(s.disco!).length], [2, 2, 2]);
});
