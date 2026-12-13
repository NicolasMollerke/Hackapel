import { ActivityIndicator, Pressable, View } from 'react-native';

import { Icon, type IconName } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';
import { colors } from '@/constants/design-tokens';

/** Cartão de "carregando". */
export function LoadingCard({ texto }: { texto: string }) {
  return (
    <View
      accessibilityLiveRegion="polite"
      className="flex-row items-center gap-gutter-md rounded-md border-2 border-light-outline bg-light-surface-container-lowest p-gutter-lg">
      {/* ActivityIndicator não aceita className para a cor: token em JS. */}
      <ActivityIndicator size="large" color={colors['light-primary']} />
      <ThemedText variant="titleSmall" className="flex-1">
        {texto}
      </ThemedText>
    </View>
  );
}

type MessageCardProps = {
  icon: IconName;
  titulo: string;
  texto: string;
  /** Mostra o botão "Tentar de novo". */
  onTentarDeNovo?: () => void;
};

/** Cartão de erro ou de estado vazio, com o botão "Tentar de novo" opcional. */
export function MessageCard({ icon, titulo, texto, onTentarDeNovo }: MessageCardProps) {
  return (
    <View
      accessibilityLiveRegion="polite"
      className="gap-gutter-md rounded-md border-2 border-light-outline bg-light-surface-container-lowest p-gutter-lg">
      <View className="flex-row items-center gap-gutter-sm">
        <Icon name={icon} className="text-headline-md text-light-on-surface" />
        <ThemedText variant="title" className="flex-1">
          {titulo}
        </ThemedText>
      </View>
      <ThemedText tone="muted">{texto}</ThemedText>
      {onTentarDeNovo ? (
        <Pressable
          onPress={onTentarDeNovo}
          accessibilityRole="button"
          accessibilityLabel="Tentar de novo"
          className="min-h-[52px] flex-row items-center justify-center gap-gutter-sm rounded bg-light-primary px-gutter-xl py-gutter-md active:bg-light-primary-container">
          <Icon name="refresh" className="text-headline-md text-light-on-primary" />
          <ThemedText variant="title" tone="onPrimary">
            Tentar de novo
          </ThemedText>
        </Pressable>
      ) : null}
    </View>
  );
}
