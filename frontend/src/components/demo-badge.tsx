import { View } from 'react-native';

import { Icon } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';

/** Selo para alertas de demonstração (origem = demonstracao): não são avisos oficiais. */
export function DemoBadge() {
  return (
    <View
      accessible
      accessibilityLabel="Demonstração: não é um aviso oficial"
      className="flex-row items-center gap-gutter-xs self-start rounded-full border border-light-outline bg-light-surface-variant px-gutter-sm py-gutter-xs">
      <Icon name="science" className="text-label-md text-light-on-surface-variant" />
      <ThemedText variant="labelSmall" tone="muted">
        Demonstração
      </ThemedText>
    </View>
  );
}
