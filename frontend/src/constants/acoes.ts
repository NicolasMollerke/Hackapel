import type { ComponentProps } from 'react';
import type MaterialIcons from '@expo/vector-icons/MaterialIcons';

import { colors } from '@/constants/design-tokens';
import type { Acao } from '@/services/api';

type IconName = ComponentProps<typeof MaterialIcons>['name'];

type AcaoInfo = {
  /** Texto curto da ação recomendada. */
  label: string;
  /** Texto da legenda do mapa. */
  legenda: string;
  /** Frase de orientação mostrada ao tocar numa área. */
  orientacao: string;
  icon: IconName;
  /** Cor sólida em JS (polígonos do mapa). */
  cor: string;
  /** Classes de fundo + texto (cartões e selos). */
  classes: string;
  /** Classe só do fundo (bolinhas da legenda). */
  bg: string;
  /** Classe só do texto sobre o fundo da ação. */
  text: string;
};

// Ordenadas da mais grave para a menos grave.
export const ACOES: Record<Acao, AcaoInfo> = {
  evacuar: {
    label: 'Evacuar',
    legenda: 'Vermelho: Evacuar',
    orientacao:
      'Saia agora para uma área alta ou um abrigo. Leve documentos, remédios e água, e desligue a energia da casa.',
    icon: 'directions-run',
    cor: colors['risk-evacuate'],
    classes: 'bg-risk-evacuate text-on-risk-evacuate',
    bg: 'bg-risk-evacuate',
    text: 'text-on-risk-evacuate',
  },
  preparar_saida: {
    label: 'Prepare a saída',
    legenda: 'Laranja: Preparar saída',
    orientacao:
      'Organize documentos, medicamentos e prepare saída imediata para área alta. Combine com a família onde se encontrar.',
    icon: 'directions-run',
    cor: colors['risk-prepare'],
    classes: 'bg-risk-prepare text-on-risk-prepare',
    bg: 'bg-risk-prepare',
    text: 'text-on-risk-prepare',
  },
  atencao: {
    label: 'Atenção',
    legenda: 'Amarelo: Atenção',
    orientacao:
      'Acompanhe os avisos da Defesa Civil e deixe uma mochila de emergência pronta com documentos e remédios.',
    icon: 'warning',
    cor: colors['risk-attention'],
    classes: 'bg-risk-attention text-on-risk-attention',
    bg: 'bg-risk-attention',
    text: 'text-on-risk-attention',
  },
};

export const ORDEM_GRAVIDADE: Acao[] = ['evacuar', 'preparar_saida', 'atencao'];
