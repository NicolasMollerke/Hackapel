import type { ReactNode } from 'react';
import { ScrollView } from 'react-native';

import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';

type ScreenProps = {
  title: string;
  subtitle?: string;
  children?: ReactNode;
};

// Estrutura comum das telas: título, subtítulo e conteúdo com rolagem.
// pt-safe-offset-* soma a área segura (notch/status bar) ao token; na web esse utilitário não existe.
export function Screen({ title, subtitle, children }: ScreenProps) {
  return (
    <ScrollView
      className="flex-1 bg-light-surface"
      contentContainerClassName="grow items-center px-page-margin pt-safe-offset-gutter-xl pb-section web:pt-gutter-xl">
      <ThemedView surface="none" className="w-full max-w-3xl gap-gutter-lg">
        <ThemedText variant="headline">{title}</ThemedText>
        {subtitle ? <ThemedText tone="muted">{subtitle}</ThemedText> : null}
        {children}
      </ThemedView>
    </ScrollView>
  );
}
