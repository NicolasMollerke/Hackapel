import { Linking, Pressable, View } from 'react-native';

import { Icon } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';
import { useModoAcessivel } from '@/hooks/use-modo-acessivel';
import { AVISO_DEMONSTRACAO } from '@/lib/pedidos';

const TELEFONES = [
  { numero: '193', nome: 'Bombeiros' },
  { numero: '199', nome: 'Defesa Civil' },
];

/** Fica acima de qualquer botão de envio: a pessoa sabe que é um teste antes de tocar. */
export function AvisoDemonstracao() {
  const { ativo: acessivel } = useModoAcessivel();
  return (
    <View className="gap-gutter-md rounded-md border-2 border-risk-attention bg-risk-attention-container p-gutter-lg">
      <View className="flex-row items-center gap-gutter-sm">
        <Icon name="science" className="text-headline-md text-on-risk-attention-container" />
        <ThemedText variant="title" tone="none" className="flex-1 text-on-risk-attention-container">
          Modo de demonstração
        </ThemedText>
      </View>
      <ThemedText tone="none" className="text-on-risk-attention-container">{AVISO_DEMONSTRACAO}</ThemedText>
      <View className="flex-row flex-wrap gap-gutter-sm">
        {TELEFONES.map(({ numero, nome }) => (
          <Pressable
            key={numero}
            onPress={() => void Linking.openURL(`tel:${numero}`).catch(() => {})}
            accessibilityRole="button"
            accessibilityLabel={`Ligar para ${nome}, ${numero.split('').join(' ')}`}
            className={`min-h-[56px] flex-row items-center justify-center gap-gutter-sm rounded border-2 border-light-outline bg-light-surface-container-lowest px-gutter-md active:bg-light-surface-container-low ${acessivel ? 'w-full' : 'grow'}`}>
            <Icon name="call" className="text-title-lg text-light-primary" />
            <ThemedText variant="titleSmall" tone="primary">
              {numero} {nome}
            </ThemedText>
          </Pressable>
        ))}
      </View>
    </View>
  );
}
