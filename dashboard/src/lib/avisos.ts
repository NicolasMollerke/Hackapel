import type { Acao, Aviso } from '../services/api';
import { fmtNivel } from './formato.ts';

/** Níveis da tela, do mais leve ao mais grave (enum acao_alerta do banco). */
export const NIVEIS: { acao: Acao; rotulo: string; descricao: string }[] = [
  { acao: 'atencao', rotulo: 'Atenção', descricao: 'Acompanhar o nível' },
  { acao: 'preparar_saida', rotulo: 'Preparar saída', descricao: 'Separar itens' },
  { acao: 'evacuar', rotulo: 'Evacuar', descricao: 'Saída imediata' },
];

/** Classes do cartão de prévia e do botão selecionado, por nível. */
export const ESTILO_NIVEL: Record<Acao, { cartao: string; selo: string; texto: string; ponto: string }> = {
  atencao: {
    cartao: 'border-risk-attention bg-risk-attention-container',
    selo: 'bg-risk-attention text-on-risk-attention',
    texto: 'text-on-risk-attention-container',
    ponto: 'bg-risk-attention',
  },
  preparar_saida: {
    cartao: 'border-risk-prepare bg-risk-prepare-container',
    selo: 'bg-risk-prepare text-on-risk-prepare',
    texto: 'text-on-risk-prepare-container',
    ponto: 'bg-risk-prepare',
  },
  evacuar: {
    cartao: 'border-risk-evacuate bg-risk-evacuate-container',
    selo: 'bg-risk-evacuate text-on-risk-evacuate',
    texto: 'text-on-risk-evacuate-container',
    ponto: 'bg-risk-evacuate',
  },
};

export const VIGENCIAS: { valor: string; rotulo: string; horas: number | null }[] = [
  { valor: '24', rotulo: '24 horas', horas: 24 },
  { valor: '48', rotulo: '48 horas', horas: 48 },
  { valor: '72', rotulo: '72 horas', horas: 72 },
  { valor: 'sem', rotulo: 'Até ser encerrado no painel', horas: null },
];

/** "A", "A e B", "A, B e C", "A, B e mais 3 áreas" */
export function listaDeNomes(nomes: string[], maximo = 3): string {
  if (nomes.length === 0) return '';
  if (nomes.length === 1) return nomes[0];
  if (nomes.length <= maximo) return `${nomes.slice(0, -1).join(', ')} e ${nomes[nomes.length - 1]}`;
  const resto = nomes.length - (maximo - 1);
  return `${nomes.slice(0, maximo - 1).join(', ')} e mais ${resto} áreas`;
}

export function tituloPadrao(acao: Acao, nomes: string[]): string {
  const rotulo = NIVEIS.find((n) => n.acao === acao)?.rotulo ?? '';
  return nomes.length ? `${rotulo} – ${listaDeNomes(nomes)}` : rotulo;
}

export function mensagemPadrao(acao: Acao, regua: string | null): string {
  const canal = regua ? `A régua do Canal São Gonçalo está em ${fmtNivel(regua)} m. ` : '';
  if (acao === 'evacuar') {
    return `${canal}Há risco de alagamento nestas áreas: saia de casa agora e vá para um local alto e seguro.`;
  }
  if (acao === 'preparar_saida') {
    return `${canal}A previsão indica risco de alagamento nestas áreas. Prepare-se para sair de casa se a Defesa Civil pedir.`;
  }
  return `${canal}Há risco de alagamento nas partes baixas destas áreas. Acompanhe os avisos da Defesa Civil.`;
}

export const ORIENTACOES_PADRAO: Record<Acao, string[]> = {
  atencao: ['Acompanhe os avisos da Defesa Civil', 'Guarde documentos e remédios em local alto', 'Em emergência, ligue 199'],
  preparar_saida: [
    'Separe documentos, remédios e roupas',
    'Combine com a família para onde ir',
    'Leve os animais de estimação junto',
    'Em emergência, ligue 199',
  ],
  evacuar: [
    'Desligue a energia elétrica e o gás',
    'Leve documentos e remédios',
    'Não atravesse áreas alagadas',
    'Em emergência, ligue 199',
  ],
};

export type SituacaoAviso = 'em_vigor' | 'encerrado' | 'expirado';

export function situacaoDoAviso(aviso: Aviso, agora = Date.now()): SituacaoAviso {
  if (aviso.encerrado) return 'encerrado';
  if (aviso.expira_em && new Date(aviso.expira_em).getTime() <= agora) return 'expirado';
  return 'em_vigor';
}

/** 125000 m² -> "12,5 ha" */
export function fmtHectares(m2: number): string {
  const ha = m2 / 10_000;
  return `${ha.toLocaleString('pt-BR', { maximumFractionDigits: ha < 10 ? 1 : 0 })} ha`;
}

/** Avisos no app que saem sozinhos nas próximas horas, o primeiro a vencer antes. */
export const avisosAVencer = (avisos: Aviso[], agora: number, horas = 6): Aviso[] =>
  avisos
    .filter((a) => !a.rascunho && a.expira_em && situacaoDoAviso(a, agora) === 'em_vigor' && Date.parse(a.expira_em) - agora <= horas * 3_600_000)
    .sort((a, b) => Date.parse(a.expira_em!) - Date.parse(b.expira_em!));
