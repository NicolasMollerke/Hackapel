import { Pressable } from 'react-native';

import { Icon, type IconName } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';

const CORES = {
  socorro: { caixa: 'border-risk-evacuate bg-risk-evacuate', texto: 'text-on-risk-evacuate' },
  forte: { caixa: 'border-light-primary bg-light-primary', texto: 'text-light-on-primary' },
  claro: { caixa: 'border-light-primary bg-light-surface-container-lowest', texto: 'text-light-primary' },
};

type Props = { icon: IconName; texto: string; cor?: keyof typeof CORES; rotulo?: string; dica?: string; aberto?: boolean; onPress: () => void };

/** Botão do modo acessível: largura toda, ícone e palavra. Cresce com a fonte do sistema. */
export function BotaoGrande({ icon, texto, cor = 'claro', rotulo, dica, aberto, onPress }: Props) {
  const { caixa, texto: cl } = CORES[cor];
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={rotulo ?? texto}
      accessibilityHint={dica}
      accessibilityState={aberto === undefined ? undefined : { expanded: aberto }}
      className={`min-h-[76px] w-full flex-row items-center gap-gutter-lg rounded-md border-2 px-gutter-lg py-gutter-md active:opacity-80 ${caixa}`}>
      <Icon name={icon} className={`text-display-lg ${cl}`} />
      <ThemedText variant="title" tone="none" className={`flex-1 ${cl}`}>{texto}</ThemedText>
    </Pressable>
  );
}
