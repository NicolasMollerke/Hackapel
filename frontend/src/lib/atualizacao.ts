// Atualização automática sem rajadas (testes/atualizacao.test.ts). Sem imports de execução.

/** Intervalo com variação de ±20%: os aparelhos não perguntam ao servidor todos no mesmo segundo. */
export function comVariacao(intervaloMs: number, sorteio: () => number = Math.random): number {
  return Math.round(intervaloMs * (0.8 + sorteio() * 0.4));
}

/** A mesma consulta já em curso (relógio, volta ao app, outra tela) reaproveita a resposta em vez de repetir. */
export function unicoEmCurso() {
  const emCurso = new Map<string, Promise<unknown>>();
  return function unico<T>(chave: string, buscar: () => Promise<T>): Promise<T> {
    const atual = emCurso.get(chave);
    if (atual) return atual as Promise<T>;
    const nova = buscar().finally(() => emCurso.delete(chave));
    emCurso.set(chave, nova);
    return nova;
  };
}
