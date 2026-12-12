import { View } from 'react-native';

import { Icon } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';

import type { MapCanvasProps } from './types';

/** react-native-maps não funciona na web: mostra um aviso no lugar do mapa. */
export function MapCanvas({ areas }: MapCanvasProps) {
  return (
    <View className="absolute inset-0 items-center justify-center gap-gutter-sm bg-light-surface-container-low p-section">
      <Icon name="map" className="text-display-lg text-light-outline" />
      <ThemedText variant="titleSmall" className="text-center">
        O mapa está disponível no app para Android e iOS.
      </ThemedText>
      <ThemedText tone="muted" className="text-center">
        {areas.length} áreas de risco nesta previsão.
      </ThemedText>
    </View>
  );
}
