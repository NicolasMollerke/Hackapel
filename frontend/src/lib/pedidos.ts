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

/** limite: o servidor pediu para esperar (429). */
export type Falha = 'sem-conexao' | 'servidor' | 'desligado' | 'limite';

export type Pedido = {
  envio: OcorrenciaEnvio;
  estado: EstadoPedido;
  protocolo: number | null;
  tentativas: number;
  /** Última resposta do servidor sobre este pedido (ISO). */
  confirmadoEm: string | null;
  /** Por que a última tentativa não deu certo. */
  falha: Falha | null;
  /** Quantos toques o servidor já confirmou. Ausente nos pedidos guardados antes da fase 9. */
  toquesConfirmados?: number;
};

/** O que aconteceu numa tentativa de envio. `esperaS`: o servidor pediu para esperar (Retry-After). */
export type Resultado = (ReciboOcorrencia & { esperaS?: number }) | { falha: Falha | 'recusado'; esperaS?: number };

export const SOS: TipoOcorrencia[] = ['socorro', 'ilhadas'];

/** Depois disso sem toque novo, o próximo SOS abre outro pedido, mesmo que o anterior siga aberto. */
export const INTERVALO_NOVO_SOS_MS = 6 * 3600_000;
const ESPERA_BASE_MS = 5_000;
const ESPERA_TETO_MS = 5 * 60_000;

/**
 * A chave identifica o pedido em todas as tentativas: reenviar nunca cria outro no servidor. Ela também é o
 * que dá acesso à situação do pedido, então usa o sorteio criptográfico do sistema quando ele existe.
 */
export function novaChave(agora = Date.now(), sorteio?: () => number): string {
  const partes = new Uint32Array(3);
  const cripto = (globalThis as { crypto?: { getRandomValues?: (a: Uint32Array) => Uint32Array } }).crypto;
  if (!sorteio && cripto?.getRandomValues) cripto.getRandomValues(partes);
  else for (let i = 0; i < partes.length; i++) partes[i] = Math.floor((sorteio ?? Math.random)() * 2 ** 32);
  return `${agora.toString(16)}-${[...partes].map((n) => n.toString(16).padStart(8, '0')).join('-')}`;
}

/** Identificador anônimo deste aparelho: sorteado uma vez e guardado. Não tem nada da pessoa. */
export const novoAparelho = () => `ap-${novaChave()}`;

/** Espera antes da próxima tentativa automática: dobra a cada falha, até 5 min, com variação de 50 a 100%. */
export function esperaDepois(falhas: number, sorteio: () => number = Math.random): number {
  const teto = Math.min(ESPERA_TETO_MS, ESPERA_BASE_MS * 2 ** Math.min(Math.max(falhas - 1, 0), 20));
  return Math.round(teto * (0.5 + sorteio() * 0.5));
}

/** Toques que o servidor já tem. Pedido antigo, já recebido, conta como todos confirmados. */
export const confirmados = (p: Pedido) => p.toquesConfirmados ?? (p.estado === 'pendente' ? 0 : p.envio.toques ?? 1);
const temToqueNovo = (p: Pedido) => SOS.includes(p.envio.tipo) && aberto(p) && (p.envio.toques ?? 1) > confirmados(p);

/** O SOS em aberto deste aparelho, se houver: tocar de novo atualiza ele em vez de criar outro. */
export function pedidoAtivo(fila: Pedido[], agora = Date.now()): Pedido | null {
  const ultimo = (p: Pedido) => Date.parse(p.envio.atualizada_em ?? p.envio.criada_em);
  return fila.find((p) => SOS.includes(p.envio.tipo) && aberto(p) && agora - ultimo(p) < INTERVALO_NOVO_SOS_MS) ?? null;
}

/** "Ainda preciso de ajuda": mais um toque, a posição nova (se houver) e o horário. */
export function tocarDeNovo(p: Pedido, posicao: { lat?: number; lon?: number }, agora = new Date()): Pedido {
  const lugar = posicao.lat !== undefined && posicao.lon !== undefined ? { lat: posicao.lat, lon: posicao.lon } : {};
  return { ...p, envio: { ...p.envio, ...lugar, toques: (p.envio.toques ?? 1) + 1, atualizada_em: agora.toISOString() } };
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

/** Ordem de envio: SOS antes de tudo, depois por ordem de criação. Toque novo num SOS aberto também sai. */
export function aEnviar(fila: Pedido[]): Pedido[] {
  const peso = (p: Pedido) => (SOS.includes(p.envio.tipo) ? 0 : 1);
  return fila
    .filter((p) => p.estado === 'pendente' || temToqueNovo(p))
    .sort((a, b) => peso(a) - peso(b) || a.envio.criada_em.localeCompare(b.envio.criada_em));
}

/**
 * Um pedido só deixa de estar pendente com resposta do servidor. `enviados`: quantos toques foram na
 * tentativa que teve esta resposta (0 numa consulta de acompanhamento).
 */
export function aplicar(p: Pedido, r: Resultado, agora = new Date(), enviados = 0): Pedido {
  if ('falha' in r) {
    if (r.falha === 'recusado') return { ...p, estado: 'recusado', tentativas: p.tentativas + 1, falha: null };
    return { ...p, tentativas: p.tentativas + 1, falha: r.falha };
  }
  if (r.chave_cliente !== p.envio.chave_cliente) return p; // resposta de outro pedido
  const toques = Math.max(p.estado === 'pendente' ? 0 : confirmados(p), enviados);
  return { ...p, estado: r.situacao, protocolo: r.protocolo, confirmadoEm: agora.toISOString(), falha: null, toquesConfirmados: toques };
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
export const TEXTO_FALHA_ENVIO: Record<Falha, string> = {
  'sem-conexao': 'Sem conexão com o servidor.',
  servidor: 'O servidor respondeu com erro.',
  desligado: 'Este servidor não está recebendo pedidos.',
  limite: 'O servidor pediu para esperar um pouco. O app tenta de novo sozinho.',
};
export const AVISO_DEMONSTRACAO =
  'Isto é uma demonstração. O que você enviar vai só para o computador deste teste e não chega à Defesa Civil nem aos Bombeiros. Em uma emergência de verdade, ligue.';

type Dependencias = {
  ler: () => Promise<string | null>;
  gravar: (texto: string) => Promise<void>;
  enviar: (envio: OcorrenciaEnvio) => Promise<Resultado>;
  acompanhar: (chave: string) => Promise<Resultado>;
  /** Identificador anônimo do aparelho (guardado no aparelho). */
  aparelho?: () => Promise<string | null>;
  relogio?: () => number;
  sorteio?: () => number;
};

type Posicao = { lat?: number; lon?: number };

/**
 * A fila do app. Regras:
 * - guarda no aparelho antes de enviar, e só grava depois de ler o que já estava guardado;
 * - envia um de cada vez e nunca em paralelo, com a mesma chave em todas as tentativas;
 * - se o armazenamento falhar, ainda tenta enviar o que está na memória;
 * - sem rede, as tentativas automáticas esperam cada vez mais (com variação, para os aparelhos não voltarem
 *   todos juntos); a pessoa pode tentar na hora. Um 429 do servidor vale até para a tentativa na hora.
 */
export function criarFila({ ler, gravar, enviar, acompanhar, aparelho = async () => null, relogio = Date.now, sorteio = Math.random }: Dependencias) {
  let fila: Pedido[] = [];
  let leitura: Promise<void> | null = null;
  let gravacao: Promise<void> = Promise.resolve();
  let envio: Promise<void> | null = null;
  let falhasSeguidas = 0;
  let naoAntesDe = 0; // espera depois de falha de rede ou do servidor
  let limiteAte = 0; // espera pedida pelo servidor (429)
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
  const trocar = async (chave: string, r: Resultado, enviados = 0) => {
    mostrar(fila.map((p) => (p.envio.chave_cliente === chave ? aplicar(p, r, new Date(), enviados) : p)));
    await salvar().catch(() => {});
  };
  const esperar = (r: Resultado) => {
    if (r.esperaS) limiteAte = relogio() + r.esperaS * 1000 + Math.round(sorteio() * 2000);
  };

  const rodar = async (automatico: boolean) => {
    await carregar().catch(() => {});
    if (relogio() < limiteAte || (automatico && relogio() < naoAntesDe)) return;
    for (let p = aEnviar(fila)[0], feitos = new Set<string>(); p; p = aEnviar(fila).find((x) => !feitos.has(x.envio.chave_cliente))!) {
      feitos.add(p.envio.chave_cliente);
      const enviado = p.envio;
      const r = await enviar(enviado);
      await trocar(enviado.chave_cliente, r, 'falha' in r ? 0 : enviado.toques ?? 1);
      esperar(r);
      if ('falha' in r && r.falha !== 'recusado') {
        naoAntesDe = relogio() + esperaDepois(++falhasSeguidas, sorteio);
        return; // sem servidor, os outros falhariam igual
      }
      falhasSeguidas = 0;
      naoAntesDe = 0;
      if (relogio() < limiteAte) return;
    }
    for (const p of fila.filter((x) => aberto(x) && x.estado !== 'pendente')) {
      const r = await acompanhar(p.envio.chave_cliente);
      esperar(r);
      if ('falha' in r) return; // fica a última situação conhecida
      await trocar(p.envio.chave_cliente, r);
    }
  };
  /** `automatico`: chamada do relógio ou da volta ao app, que respeita a espera depois de uma falha. */
  const sincronizar = ({ automatico = false } = {}): Promise<void> =>
    (envio ??= rodar(automatico).finally(() => (envio = null)));
  const depois = () => void (envio ?? Promise.resolve()).then(() => sincronizar());
  const meuAparelho = () => aparelho().catch(() => null);

  return {
    atual: () => fila,
    assinar: (f: () => void) => {
      ouvintes.add(f);
      return () => void ouvintes.delete(f);
    },
    sincronizar,
    /** Devolve se o pedido ficou guardado no aparelho. O envio segue por conta própria. */
    criar: async (dados: Omit<OcorrenciaEnvio, 'chave_cliente' | 'criada_em'>): Promise<boolean> => {
      const ap = await meuAparelho();
      mostrar([novoPedido({ ...dados, ...(ap ? { aparelho: ap } : {}) }, new Date(relogio())), ...fila]);
      const guardado = await salvar().then(() => true, () => false);
      // Um envio em curso pode já ter passado do fim da lista: roda outro em seguida.
      depois();
      return guardado;
    },
    /** SOS: com um pedido ativo, soma um toque nele; senão, cria um novo. */
    socorro: async (posicao: Posicao): Promise<{ guardado: boolean; novo: boolean }> => {
      await carregar().catch(() => {});
      const [ap, agora] = [await meuAparelho(), new Date(relogio())];
      const ativo = pedidoAtivo(fila, agora.getTime());
      if (ativo) mostrar(fila.map((p) => (p === ativo ? tocarDeNovo(p, posicao, agora) : p)));
      else mostrar([novoPedido({ tipo: 'socorro', ...posicao, ...(ap ? { aparelho: ap } : {}) }, agora), ...fila]);
      const guardado = await salvar().then(() => true, () => false);
      depois();
      return { guardado, novo: !ativo };
    },
  };
}
