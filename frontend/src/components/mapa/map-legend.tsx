import { View } from 'react-native';

import { ThemedText } from '@/components/themed-text';
import { ACOES, ORDEM_GRAVIDADE } from '@/constants/acoes';

/** Legenda das três cores de ação. */
export function MapLegend() {
  return (
    <View
      accessibilityLabel="Legenda do mapa"
      className="gap-gutter-xs rounded-md border-2 border-light-outline bg-light-surface-container-lowest px-gutter-sm py-gutter-xs">
      {ORDEM_GRAVIDADE.map((acao) => (
        <View key={acao} className="flex-row items-center gap-gutter-xs">
          <View className={`h-3 w-3 rounded-full ${ACOES[acao].bg}`} />
          <ThemedText variant="labelSmall">{ACOES[acao].legenda}</ThemedText>
        </View>
      ))}
    </View>
  );
}
