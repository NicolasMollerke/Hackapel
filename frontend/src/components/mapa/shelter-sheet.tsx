import { View } from 'react-native';

import { Icon } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';

/** Painel inferior de abrigos. O backend ainda não tem abrigos: estado vazio. */
export function ShelterSheet() {
  return (
    <View
      accessibilityLabel="Abrigos"
      className="w-full gap-gutter-md border-t-2 border-light-outline bg-light-surface-container-lowest px-gutter-lg pb-safe-offset-gutter-lg pt-gutter-sm web:pb-gutter-lg">
      <View className="h-1 w-10 self-center rounded-full bg-light-outline-variant" />
      <View className="flex-row items-center gap-gutter-md">
        <View className="h-12 w-12 items-center justify-center rounded-full bg-light-surface-container">
          <Icon name="home-work" className="text-headline-md text-light-primary" />
        </View>
        <View className="flex-1 gap-gutter-xs">
          <ThemedText variant="title">Lista de abrigos em breve</ThemedText>
          <ThemedText tone="muted">
            Os abrigos vão aparecer aqui com vagas e distância até você.
          </ThemedText>
        </View>
      </View>
    </View>
  );
}
