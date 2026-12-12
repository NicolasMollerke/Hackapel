import { Pressable, View } from 'react-native';

import { Icon } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';
import { horaMinuto } from '@/lib/formato';

type OfflineBannerProps = {
  /** O que foi salvo, ex.: "mapa salvo", "avisos salvos". */
  descricao: string;
  salvoEm: Date;
  onAtualizar: () => void;
};

/** Faixa "Offline – <descricao> às HH:MM" com o botão Atualizar. */
export function OfflineBanner({ descricao, salvoEm, onAtualizar }: OfflineBannerProps) {
  return (
    <View className="flex-row items-center justify-between gap-gutter-sm bg-light-inverse-surface px-gutter-lg py-gutter-xs">
      <View className="flex-1 flex-row items-center gap-gutter-xs">
        <Icon name="cloud-off" className="text-title-lg text-light-inverse-on-surface" />
        <ThemedText variant="label" tone="none" className="flex-1 text-light-inverse-on-surface">
          Offline – {descricao} às {horaMinuto(salvoEm)}
        </ThemedText>
      </View>
      <Pressable
        onPress={onAtualizar}
        accessibilityRole="button"
        accessibilityLabel="Tentar atualizar"
        className="min-h-12 justify-center rounded px-gutter-sm active:bg-light-secondary">
        <ThemedText variant="label" tone="none" className="text-light-inverse-primary">
          Atualizar
        </ThemedText>
      </Pressable>
    </View>
  );
}
