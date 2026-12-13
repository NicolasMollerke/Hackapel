// Modo acessível: o que dizer, em linguagem simples. Sem React e sem imports de execução (testes/acessivel.test.ts).
import type { EstadoPedido } from '@/lib/pedidos';
import type { Acao } from '@/services/api';

export const CHAVE_MODO = 'modo-acessivel:v1';
/** O que a pessoa escolheu; null enquanto ela não escolheu. */
export type Escolha = 'ligado' | 'desligado' | null;
export type Sistema = { escalaFonte: number; negrito: boolean; leitorDeTela: boolean };

/** A partir daqui a fonte do sistema conta como grande. */
export const FONTE_GRANDE = 1.3;
export const pedeAcessivel = (s: Sistema) => s.escalaFonte >= FONTE_GRANDE || s.negrito || s.leitorDeTela;
/** A escolha da pessoa vence sempre; sem escolha, vale o que o aparelho já usa. */
export const modoAtivo = (escolha: Escolha, sistema: Sistema) => (escolha === null ? pedeAcessivel(sistema) : escolha === 'ligado');
export const lerEscolha = (texto: string | null): Escolha => (texto === 'ligado' || texto === 'desligado' ? texto : null);

/** "agora há pouco", "há 10 minutos", "há 3 horas", "há 2 dias". */
export function haQuanto(data: Date, agora = new Date()): string {
  const min = Math.max(0, Math.floor((agora.getTime() - data.getTime()) / 60_000));
  if (min < 1) return 'agora há pouco';
  if (min < 60) return `há ${min} ${min === 1 ? 'minuto' : 'minutos'}`;
  const h = Math.floor(min / 60);
  if (h < 24) return `há ${h} ${h === 1 ? 'hora' : 'horas'}`;
  const d = Math.floor(h / 24);
  return `há ${d} ${d === 1 ? 'dia' : 'dias'}`;
}

export type Nivel = 'sem_risco' | 'atencao' | 'saia' | 'sem_resposta' | 'buscando';
export type SituacaoSimples = { nivel: Nivel; titulo: string; frase: string };

type Entrada = {
  avisos: 'carregando' | 'sem-conexao' | 'servidor' | 'pronto';
  /** Os avisos são os salvos no aparelho: falta conexão ou o servidor falhou. */
  antigos: boolean;
  local: 'buscando' | 'sem-permissao' | 'fora' | 'ok';
  /** Ação do aviso em vigor para a região da pessoa. */
  acao: Acao | null;
  /** A pessoa está dentro de uma área do mapa publicado. O mapa pode ser de um cenário: sozinho, nunca manda sair. */
  noMapa: boolean;
  avisosEmPelotas: number;
};

const LIGUE = 'Na dúvida, ligue 199.';

/**
 * O cartão grande. "Sem risco" só com resposta nova do servidor e com o lugar da pessoa conhecido:
 * sem uma das duas coisas, o app diz que não sabe.
 */
export function situacaoSimples(e: Entrada): SituacaoSimples {
  if (e.avisos === 'carregando') return { nivel: 'buscando', titulo: 'PROCURANDO', frase: 'Estamos buscando os avisos. Espere um momento.' };
  if (e.avisos !== 'pronto') {
    const motivo = e.avisos === 'sem-conexao' ? 'O celular está sem internet.' : 'O sistema não respondeu.';
    return { nivel: 'sem_resposta', titulo: 'NÃO SABEMOS AGORA', frase: `${motivo} Isso não quer dizer que não há risco. ${LIGUE}` };
  }
  if (e.local === 'ok' && e.acao === 'evacuar') {
    return { nivel: 'saia', titulo: 'SAIA AGORA', frase: 'Vá para um lugar alto ou para um abrigo. Leve documentos e remédios. Não entre na água.' };
  }
  if (e.local === 'ok' && e.acao === 'preparar_saida') {
    return { nivel: 'atencao', titulo: 'ATENÇÃO', frase: 'Prepare-se para sair de casa. Separe documentos, remédios e água, e combine para onde ir.' };
  }
  if (e.local === 'ok' && e.acao === 'atencao') {
    return { nivel: 'atencao', titulo: 'ATENÇÃO', frase: 'Pode alagar perto de você. Fique de olho nos avisos e deixe documentos e remédios à mão.' };
  }
  if (e.antigos) {
    return { nivel: 'sem_resposta', titulo: 'NÃO SABEMOS AGORA', frase: `O celular não conseguiu buscar avisos novos. Isso não quer dizer que não há risco. ${LIGUE}` };
  }
  const emPelotas = e.avisosEmPelotas > 0 ? 'Há avisos da Defesa Civil em Pelotas: veja em "Ver mais". ' : '';
  if (e.local === 'sem-permissao') return { nivel: 'sem_resposta', titulo: 'NÃO SABEMOS ONDE VOCÊ ESTÁ', frase: `${emPelotas}Ligue a localização do celular para ver a sua região. ${LIGUE}` };
  if (e.local === 'buscando') return { nivel: 'buscando', titulo: 'PROCURANDO', frase: `${emPelotas}Estamos procurando onde você está.` };
  if (e.local === 'fora') return { nivel: 'sem_resposta', titulo: 'VOCÊ ESTÁ FORA DE PELOTAS', frase: `${emPelotas}Este aplicativo só tem avisos para Pelotas.` };
  if (e.noMapa) return { nivel: 'atencao', titulo: 'ATENÇÃO', frase: 'O lugar onde você está pode alagar, segundo o mapa da Defesa Civil. Fique de olho nos avisos.' };
  return { nivel: 'sem_risco', titulo: 'SEM RISCO', frase: 'Não há aviso para a sua região agora. Se a água subir, saia e ligue 199.' };
}

/** O que o botão "Ouvir" lê. Maiúsculas viram minúsculas: alguns leitores soletram. */
export const textoFalado = (s: SituacaoSimples, lugar: string | null, atualizado: string | null) =>
  [lugar ? `Sua região: ${lugar}.` : '', `${s.titulo.charAt(0)}${s.titulo.slice(1).toLowerCase()}.`, s.frase.replace('199', '1 9 9'), atualizado ? `Atualizado ${atualizado}.` : ''].filter(Boolean).join(' ');

export type Depois = { titulo: string; frase: string; chegou: boolean };

/** Depois do pedido de socorro: o que aconteceu, sem prometer que alguém foi avisado. */
export function depoisDoSocorro(estado: EstadoPedido, toques: number): Depois {
  const repetido = toques > 1 ? ` Você já pediu ${toques} vezes: continua sendo o mesmo pedido.` : '';
  if (estado === 'pendente') {
    return { chegou: false, titulo: 'O pedido ainda não saiu do celular', frase: `Ele está guardado e o aplicativo tenta de novo sozinho. Deixe o aplicativo aberto.${repetido}` };
  }
  if (estado === 'recusado') return { chegou: false, titulo: 'O pedido não foi aceito', frase: 'Faça outro pedido ou ligue.' };
  if (estado === 'em_atendimento') return { chegou: true, titulo: 'Seu pedido está sendo visto', frase: `Alguém da central de teste abriu o seu pedido.${repetido}` };
  if (estado === 'recebida') return { chegou: true, titulo: 'Seu pedido chegou', frase: `Ele está na central de teste.${repetido}` };
  return { chegou: true, titulo: 'Seu pedido foi encerrado', frase: 'Se ainda precisa de ajuda, peça de novo ou ligue.' };
}

export const DEMONSTRACAO_SIMPLES = 'Isto é um teste. Nenhuma equipe vai até você. Se for de verdade, ligue 199 ou 193.';
