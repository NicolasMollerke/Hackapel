import { View } from 'react-native';

import { Icon } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';

type OrientacoesCardProps = {
  orientacoes: string[];
  /** Título do alerta de onde vêm as orientações. */
  origem: string;
};

/** Lista "o que fazer" do alerta mais relevante para o usuário. */
export function OrientacoesCard({ orientacoes, origem }: OrientacoesCardProps) {
  return (
    <View
      accessibilityLabel="O que fazer"
      className="gap-gutter-sm rounded-md border-2 border-light-outline bg-light-surface-container-low p-gutter-lg">
      <ThemedText variant="title">O que fazer</ThemedText>
      <ThemedText variant="label" tone="muted">
        Orientações do aviso: {origem}
      </ThemedText>
      {orientacoes.map((item) => (
        <View key={item} className="min-h-[48px] flex-row items-start gap-gutter-sm">
          <Icon name="check-circle" className="text-headline-md text-light-primary" />
          <ThemedText variant="bodyLarge" className="flex-1">
            {item}
          </ThemedText>
        </View>
      ))}
    </View>
  );
}
