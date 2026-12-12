import { View, type ViewProps } from 'react-native';

// Superfícies do design system (classes geradas a partir de design-tokens.js).
const SURFACES = {
  background: 'bg-light-surface',
  card: 'bg-light-surface-container-lowest border-2 border-light-outline rounded-md',
  subtle: 'bg-light-surface-container-low rounded',
  none: '',
} as const;

export type ThemedViewProps = ViewProps & {
  surface?: keyof typeof SURFACES;
};

export function ThemedView({ surface = 'background', className = '', ...rest }: ThemedViewProps) {
  return <View className={`${SURFACES[surface]} ${className}`} {...rest} />;
}
