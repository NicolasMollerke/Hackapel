// Fila de pedidos e relatos guardada no aparelho. Sem React e sem imports de execução: testado com
// `node --test "testes/*.test.ts"`.
import type { OcorrenciaEnvio, ReciboOcorrencia, TipoOcorrencia } from '@/services/api';

export const CHAVE_FILA = 'pedidos:v1';
const GUARDAR_ENVIADOS = 20;

/**
 * pendente: só neste aparelho. recusado: o servidor leu e não aceitou o formato.
 * Os outros vêm do servidor e significam que ele recebeu.
 */
export type EstadoPedido = 'pendente' | 'recusado' | 'recebida' | 'em_atendimento' | 'atendida' | 'encerrada';

export type Pedido = {
  envio: OcorrenciaEnvio;
  estado: EstadoPedido;
  protocolo: number | null;
  tentativas: number;
  /** Última resposta do servidor sobre este pedido (ISO). */
  confirmadoEm: string | null;
  /** Por que a última tentativa não deu certo. */
  falha: 'sem-conexao' | 'servidor' | 'desligado' | null;
};

/** O que aconteceu numa tentativa de envio. */
export type Resultado = ReciboOcorrencia | { falha: 'sem-conexao' | 'servidor' | 'desligado' | 'recusado' };

export const SOS: TipoOcorrencia[] = ['socorro', 'ilhadas'];

/** A chave identifica o pedido em todas as tentativas: reenviar nunca cria outro no servidor. */
export function novaChave(agora = Date.now(), sorteio: () => number = Math.random): string {
  const parte = () => Math.floor(sorteio() * 2 ** 32).toString(16).padStart(8, '0');
  return `${agora.toString(16)}-${parte()}-${parte()}-${parte()}`;
}

export function novoPedido(dados: Omit<OcorrenciaEnvio, 'chave_cliente' | 'criada_em'>, agora = new Date()): Pedido {
  return {
    envio: { ...dados, chave_cliente: novaChave(agora.getTime()), criada_em: agora.toISOString() },
    estado: 'pendente', protocolo: null, tentativas: 0, confirmadoEm: null, falha: null,
  };
}

/** Mais novos primeiro. Pendentes nunca saem da lista; dos já resolvidos ficam os 20 mais novos. */
export function organizar(fila: Pedido[]): Pedido[] {
  const ordenada = [...fila].sort((a, b) => b.envio.criada_em.localeCompare(a.envio.criada_em));
  let resolvidos = 0;
  return ordenada.filter((p) => aberto(p) || ++resolvidos <= GUARDAR_ENVIADOS);
}

export const aberto = (p: Pedido) => p.estado === 'pendente' || p.estado === 'recebida' || p.estado === 'em_atendimento';

/** Ordem de envio: SOS antes de tudo, depois por ordem de criação. */
export function aEnviar(fila: Pedido[]): Pedido[] {
  const peso = (p: Pedido) => (SOS.includes(p.envio.tipo) ? 0 : 1);
  return fila
    .filter((p) => p.estado === 'pendente')
    .sort((a, b) => peso(a) - peso(b) || a.envio.criada_em.localeCompare(b.envio.criada_em));
}

/** Um pedido só deixa de estar pendente com resposta do servidor. */
export function aplicar(p: Pedido, r: Resultado, agora = new Date()): Pedido {
  if ('falha' in r) {
    if (r.falha === 'recusado') return { ...p, estado: 'recusado', tentativas: p.tentativas + 1, falha: null };
    return { ...p, tentativas: p.tentativas + 1, falha: r.falha };
  }
  if (r.chave_cliente !== p.envio.chave_cliente) return p; // resposta de outro pedido
  return { ...p, estado: r.situacao, protocolo: r.protocolo, confirmadoEm: agora.toISOString(), falha: null };
}

/** Texto guardado -> fila. Item ilegível é ignorado sem perder os outros. */
export function lerFila(texto: string | null): Pedido[] {
  if (!texto) return [];
  try {
    const lista = JSON.parse(texto) as Pedido[];
    return Array.isArray(lista)
      ? organizar(lista.filter((p) => typeof p?.envio?.chave_cliente === 'string' && typeof p.envio.criada_em === 'string' && !!p.estado))
      : [];
  } catch {
    return [];
  }
}

/** O que dizer à pessoa. Nunca promete que alguém foi avisado. */
export const TEXTO_ESTADO: Record<EstadoPedido, { titulo: string; texto: string }> = {
  pendente: { titulo: 'Ainda não enviado', texto: 'Está guardado só neste aparelho. O app tenta de novo enquanto estiver aberto.' },
  recusado: { titulo: 'Não foi aceito', texto: 'O servidor não conseguiu ler este registro. Faça outro.' },
  recebida: { titulo: 'Recebido pela central de teste', texto: 'O registro chegou ao computador da demonstração. Nenhuma equipe real foi avisada.' },
  em_atendimento: { titulo: 'Em atendimento na central de teste', texto: 'Alguém abriu o registro na demonstração. Nenhuma equipe real foi avisada.' },
  atendida: { titulo: 'Marcado como atendido', texto: 'A central de teste concluiu este registro.' },
  encerrada: { titulo: 'Encerrado', texto: 'A central de teste encerrou este registro.' },
};
export const TEXTO_FALHA_ENVIO: Record<'sem-conexao' | 'servidor' | 'desligado', string> = {
  'sem-conexao': 'Sem conexão com o servidor.',
  servidor: 'O servidor respondeu com erro.',
  desligado: 'Este servidor não está recebendo pedidos.',
};
export const AVISO_DEMONSTRACAO =
  'Isto é uma demonstração. O que você enviar vai só para o computador deste teste e não chega à Defesa Civil nem aos Bombeiros. Em uma emergência de verdade, ligue.';

type Dependencias = {
  ler: () => Promise<string | null>;
  gravar: (texto: string) => Promise<void>;
  enviar: (envio: OcorrenciaEnvio) => Promise<Resultado>;
  acompanhar: (chave: string) => Promise<Resultado>;
};

/**
 * A fila do app. Regras:
 * - guarda no aparelho antes de enviar, e só grava depois de ler o que já estava guardado;
 * - envia um de cada vez e nunca em paralelo, com a mesma chave em todas as tentativas;
 * - se o armazenamento falhar, ainda tenta enviar o que está na memória.
 */
export function criarFila({ ler, gravar, enviar, acompanhar }: Dependencias) {
  let fila: Pedido[] = [];
  let leitura: Promise<void> | null = null;
  let gravacao: Promise<void> = Promise.resolve();
  let envio: Promise<void> | null = null;
  const ouvintes = new Set<() => void>();

  const mostrar = (nova: Pedido[]) => {
    fila = organizar(nova);
    ouvintes.forEach((f) => f());
  };
  const carregar = () =>
    (leitura ??= ler().then(
      (texto) => {
        const daMemoria = new Set(fila.map((p) => p.envio.chave_cliente));
        mostrar([...fila, ...lerFila(texto).filter((p) => !daMemoria.has(p.envio.chave_cliente))]);
      },
      (erro) => {
        leitura = null; // tenta de novo na próxima
        throw erro;
      },
    ));
  const salvar = async () => {
    await carregar(); // sem ler antes, gravar apagaria os pedidos já guardados
    const minha = gravacao.catch(() => {}).then(() => gravar(JSON.stringify(fila)));
    gravacao = minha;
    await minha;
  };
  const trocar = async (chave: string, r: Resultado) => {
    mostrar(fila.map((p) => (p.envio.chave_cliente === chave ? aplicar(p, r) : p)));
    await salvar().catch(() => {});
  };

  const rodar = async () => {
    await carregar().catch(() => {});
    for (let p = aEnviar(fila)[0], feitos = new Set<string>(); p; p = aEnviar(fila).find((x) => !feitos.has(x.envio.chave_cliente))!) {
      feitos.add(p.envio.chave_cliente);
      const r = await enviar(p.envio);
      await trocar(p.envio.chave_cliente, r);
      if ('falha' in r && r.falha !== 'recusado') return; // sem servidor, os outros falhariam igual
    }
    for (const p of fila.filter((x) => aberto(x) && x.estado !== 'pendente')) {
      const r = await acompanhar(p.envio.chave_cliente);
      if ('falha' in r) return; // fica a última situação conhecida
      await trocar(p.envio.chave_cliente, r);
    }
  };
  const sincronizar = (): Promise<void> => (envio ??= rodar().finally(() => (envio = null)));

  return {
    atual: () => fila,
    assinar: (f: () => void) => {
      ouvintes.add(f);
      return () => void ouvintes.delete(f);
    },
    sincronizar,
    /** Devolve se o pedido ficou guardado no aparelho. O envio segue por conta própria. */
    criar: async (dados: Omit<OcorrenciaEnvio, 'chave_cliente' | 'criada_em'>): Promise<boolean> => {
      mostrar([novoPedido(dados), ...fila]);
      const guardado = await salvar().then(() => true, () => false);
      // Um envio em curso pode já ter passado do fim da lista: roda outro em seguida.
      void (envio ?? Promise.resolve()).then(sincronizar);
      return guardado;
    },
  };
}
