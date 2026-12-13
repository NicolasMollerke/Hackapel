import { Pressable, View } from 'react-native';

import { ThemedText } from '@/components/themed-text';
import { Icon } from '@/components/icon';
import { ACOES } from '@/constants/acoes';
import type { Acao } from '@/services/api';

type ZoneDetailCardProps = {
  acao: Acao;
  onFechar: () => void;
};

/** Detalhe da área tocada no mapa: ação recomendada e orientação. */
export function ZoneDetailCard({ acao, onFechar }: ZoneDetailCardProps) {
  const info = ACOES[acao];

  return (
    <View
      accessibilityLabel="Detalhes da área de risco"
      className="gap-gutter-sm rounded-md border-2 border-light-outline bg-light-surface-container-lowest p-gutter-lg">
      <View className="flex-row items-start justify-between gap-gutter-sm">
        <View className="flex-1 gap-gutter-xs">
          <View className={`flex-row items-center gap-gutter-xs self-start rounded-full px-gutter-sm py-gutter-xs ${info.bg}`}>
            <Icon name={info.icon} className={`text-label-md ${info.text}`} />
            <ThemedText variant="labelSmall" tone="none" className={info.text}>
              {info.label}
            </ThemedText>
          </View>
          <ThemedText variant="title">Ação recomendada: {info.label}</ThemedText>
        </View>
        <Pressable
          onPress={onFechar}
          accessibilityRole="button"
          accessibilityLabel="Fechar detalhes da área"
          className="h-[56px] w-[56px] items-center justify-center rounded active:bg-light-surface-container-low">
          <Icon name="close" className="text-headline-md text-light-on-surface" />
        </Pressable>
      </View>
      <ThemedText variant="bodyLarge">{info.orientacao}</ThemedText>
    </View>
  );
}
