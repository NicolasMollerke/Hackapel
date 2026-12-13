// Fase 9: SOS repetido vira o mesmo pedido, e a fila não faz rajadas nem ignora o limite do servidor.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { aEnviar, criarFila, esperaDepois, novaChave, pedidoAtivo, novoPedido, INTERVALO_NOVO_SOS_MS, type Pedido, type Resultado } from '../src/lib/pedidos.ts';
import type { OcorrenciaEnvio } from '../src/services/api.ts';

const APARELHO = 'aparelho-teste-0000001';

/** Servidor de mentira que soma toques por chave, como o de verdade. */
function montar({ online = true } = {}) {
  const servidor = new Map<string, number>(); // chave -> toques
  const s = { online, relogio: 0, chamadas: 0, simultaneas: 0, pico: 0, limite: 0 as number, reciboNoLimite: true, enviados: [] as OcorrenciaEnvio[] };
  const dormir = () => new Promise((f) => setTimeout(f, 2));
  const recibo = (e: OcorrenciaEnvio) => ({ chave_cliente: e.chave_cliente, protocolo: 1, situacao: 'recebida' as const, recebida_em: '', toques: servidor.get(e.chave_cliente)! });
  const fila = criarFila({
    ler: async () => null,
    gravar: async () => {},
    aparelho: async () => APARELHO,
    relogio: () => s.relogio,
    sorteio: () => 0.5,
    enviar: async (e): Promise<Resultado> => {
      s.chamadas++;
      s.enviados.push(e);
      s.pico = Math.max(s.pico, ++s.simultaneas);
      await dormir();
      s.simultaneas--;
      if (!s.online) return { falha: 'sem-conexao' };
      if (s.limite) {
        if (!s.reciboNoLimite) return { falha: 'limite', esperaS: s.limite };
        servidor.set(e.chave_cliente, Math.max(servidor.get(e.chave_cliente) ?? 0, e.toques ?? 1));
        return { ...recibo(e), esperaS: s.limite };
      }
      servidor.set(e.chave_cliente, Math.max(servidor.get(e.chave_cliente) ?? 0, e.toques ?? 1));
      return recibo(e);
    },
    acompanhar: async (chave) => (s.online ? { chave_cliente: chave, protocolo: 1, situacao: 'recebida', recebida_em: '', toques: servidor.get(chave) ?? 1 } : { falha: 'sem-conexao' }),
  });
  return { s, servidor, fila };
}
const assentar = () => new Promise((f) => setTimeout(f, 120));

test('dez toques seguidos viram um pedido só, com dez toques', async () => {
  const { s, servidor, fila } = montar();
  for (let i = 0; i < 10; i++) await fila.socorro({ lat: -31.77, lon: -52.31 + i / 1000 });
  await assentar();
  assert.equal(fila.atual().length, 1);
  assert.equal(servidor.size, 1);
  const p = fila.atual()[0];
  assert.deepEqual([p.envio.toques, p.toquesConfirmados, p.envio.aparelho, p.envio.lon], [10, 10, APARELHO, -52.301]);
  assert.equal(s.pico, 1); // nunca dois envios ao mesmo tempo
  assert.ok(s.chamadas <= 10);
});

test('o pedido ativo segura um novo até ser encerrado ou passar o intervalo', () => {
  const agora = new Date(Date.UTC(2026, 11, 13, 12));
  const p: Pedido = { ...novoPedido({ tipo: 'socorro' }, agora), estado: 'recebida' };
  assert.equal(pedidoAtivo([p], agora.getTime()), p);
  assert.equal(pedidoAtivo([{ ...p, estado: 'atendida' }], agora.getTime()), null);
  assert.equal(pedidoAtivo([p], agora.getTime() + INTERVALO_NOVO_SOS_MS + 1), null);
  assert.equal(pedidoAtivo([{ ...p, envio: { ...p.envio, tipo: 'relato' } }], agora.getTime()), null);
});

test('toque novo num pedido já recebido volta para a fila de envio', () => {
  const p: Pedido = { ...novoPedido({ tipo: 'socorro' }), estado: 'recebida', toquesConfirmados: 1 };
  assert.deepEqual(aEnviar([p]), []);
  assert.equal(aEnviar([{ ...p, envio: { ...p.envio, toques: 2 } }]).length, 1);
});

test('espera crescente, com teto e variação aleatória', () => {
  const meio = (n: number) => esperaDepois(n, () => 0.5);
  assert.ok(meio(1) < meio(2) && meio(2) < meio(3) && meio(3) < meio(4));
  assert.equal(meio(30), meio(40)); // teto
  assert.notEqual(esperaDepois(3, () => 0), esperaDepois(3, () => 0.99)); // aparelhos diferentes não voltam juntos
});

test('sem rede, as tentativas automáticas esperam: nada de rajada', async () => {
  const { s, fila } = montar({ online: false });
  await fila.socorro({});
  await assentar();
  const depoisDoToque = s.chamadas;
  for (let i = 0; i < 20; i++) await fila.sincronizar({ automatico: true }); // relógio parado: ninguém tenta de novo
  assert.equal(s.chamadas, depoisDoToque);
  s.relogio += 10 * 60_000;
  s.online = true;
  await fila.sincronizar({ automatico: true });
  assert.equal(fila.atual()[0].estado, 'recebida');
});

test('429 com recibo confirma o pedido e respeita o Retry-After, até no toque', async () => {
  const { s, fila } = montar();
  s.limite = 30;
  await fila.socorro({});
  await assentar();
  assert.equal(fila.atual()[0].estado, 'recebida');
  s.limite = 0;
  const antes = s.chamadas;
  await fila.socorro({}); // toque novo dentro da espera pedida pelo servidor: guarda, não envia
  await assentar();
  assert.equal(s.chamadas, antes);
  assert.equal(fila.atual()[0].envio.toques, 2);
  s.relogio += 31_000;
  await fila.sincronizar();
  assert.equal(fila.atual()[0].toquesConfirmados, 2);
});

test('429 sem recibo deixa o pedido pendente, sem perder', async () => {
  const { s, fila } = montar();
  s.limite = 5;
  s.reciboNoLimite = false;
  await fila.socorro({});
  await assentar();
  assert.deepEqual([fila.atual()[0].estado, fila.atual()[0].falha], ['pendente', 'limite']);
});

test('a chave usa o sorteio do sistema quando existe', () => {
  const chaves = new Set(Array.from({ length: 200 }, () => novaChave()));
  assert.equal(chaves.size, 200);
  for (const c of chaves) assert.match(c, /^[a-f0-9-]{16,64}$/);
});
