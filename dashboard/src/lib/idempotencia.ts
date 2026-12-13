/*
 * Clique duplo e envio repetido (testes/idempotencia.test.ts). Sem imports: roda no navegador e no node --test.
 *
 * - Um pedido igual a outro ainda em curso (mesmo método, caminho e corpo) reaproveita a mesma resposta:
 *   nem o segundo clique nem duas telas pedindo a mesma lista mandam outra requisição.
 * - Gravações (POST, PUT, PATCH, DELETE) levam uma Idempotency-Key. Ela só muda depois de dar certo: se a
 *   resposta se perdeu e a pessoa tenta de novo, o servidor devolve o que já gravou em vez de gravar outra vez.
 */

const GRAVACOES = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);
const VALIDADE_MS = 10 * 60_000; // menor que a do servidor (15 min)
const MAXIMO = 200;

const sortear = () =>
  globalThis.crypto?.randomUUID?.() ?? `${Date.now().toString(16)}-${Math.random().toString(16).slice(2)}`;

export function criarControle(agora: () => number = Date.now) {
  const emCurso = new Map<string, Promise<unknown>>();
  const chaves = new Map<string, { chave: string; ate: number }>();

  return function controlar<T>(metodo: string, caminho: string, corpo: string, fazer: (chave: string | null) => Promise<T>): Promise<T> {
    const id = `${metodo} ${caminho}\n${corpo}`;
    const atual = emCurso.get(id);
    if (atual) return atual as Promise<T>;
    let chave: string | null = null;
    if (GRAVACOES.has(metodo)) {
      let guardada = chaves.get(id);
      if (!guardada || guardada.ate < agora()) {
        guardada = { chave: sortear(), ate: agora() + VALIDADE_MS };
        chaves.set(id, guardada);
        if (chaves.size > MAXIMO) chaves.delete(chaves.keys().next().value!);
      }
      chave = guardada.chave;
    }
    const pedido = fazer(chave)
      .then((r) => {
        chaves.delete(id); // deu certo: a mesma ação de novo é outra gravação
        return r;
      })
      .finally(() => emCurso.delete(id));
    emCurso.set(id, pedido);
    return pedido;
  };
}
