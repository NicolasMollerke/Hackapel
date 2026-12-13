import { Image } from 'expo-image';
import { useFocusEffect } from 'expo-router';
import { setStatusBarStyle } from 'expo-status-bar';
import { useCallback, type ReactNode } from 'react';
import { ScrollView } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';

type ScreenProps = {
  title: string;
  subtitle?: string;
  children?: ReactNode;
};

// Estrutura comum das telas: logo, título, subtítulo e conteúdo com rolagem.
// O topo começa abaixo da barra de status/notch (24 = gutter-xl).
export function Screen({ title, subtitle, children }: ScreenProps) {
  const { top } = useSafeAreaInsets();
  // Fundo claro: ícones escuros na barra de status enquanto esta tela estiver aberta.
  useFocusEffect(useCallback(() => setStatusBarStyle('dark'), []));
  return (
    <ScrollView
      className="flex-1 bg-light-surface"
      contentContainerStyle={{ paddingTop: top + 24 }}
      contentContainerClassName="grow items-center px-page-margin pb-section">
      <ThemedView surface="none" className="w-full max-w-3xl gap-gutter-lg">
        <Image
          source={require('@/assets/images/logo.png')}
          accessibilityLabel="PluVigia Pelotas"
          contentFit="contain"
          style={{ width: 140, height: 48 }}
        />
        <ThemedText variant="headline">{title}</ThemedText>
        {subtitle ? <ThemedText tone="muted">{subtitle}</ThemedText> : null}
        {children}
      </ThemedView>
    </ScrollView>
  );
}
