import { Image } from 'expo-image';
import { useFocusEffect } from 'expo-router';
import { setStatusBarStyle } from 'expo-status-bar';
import { useCallback, useEffect, useState } from 'react';
import { View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Icon } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';
import { horaComH, horaMinuto } from '@/lib/formato';

type StatusHeaderProps = {
  /** null enquanto conecta. */
  online: boolean | null;
  atualizadoEm: Date | null;
};

function useHoraAtual() {
  const [agora, setAgora] = useState(() => new Date());
  useEffect(() => {
    const timer = setInterval(() => setAgora(new Date()), 30_000);
    return () => clearInterval(timer);
  }, []);
  return agora;
}

/** Topo institucional com status Online/Offline e horário da última atualização. */
export function StatusHeader({ online, atualizadoEm }: StatusHeaderProps) {
  const agora = useHoraAtual();
  // Altura da barra de status/notch: o topo começa abaixo dela (12 = gutter-md).
  const { top } = useSafeAreaInsets();
  // Fundo azul: ícones claros na barra de status enquanto esta tela estiver aberta.
  useFocusEffect(useCallback(() => setStatusBarStyle('light'), []));

  const status =
    online === null
      ? { icon: 'sync' as const, label: 'Conectando' }
      : online
        ? { icon: 'cloud-done' as const, label: 'Online' }
        : { icon: 'cloud-off' as const, label: 'Offline' };

  return (
    <View
      accessibilityRole="header"
      style={{ paddingTop: top + 12 }}
      className="z-30 gap-gutter-xs border-b-2 border-light-outline bg-light-primary px-gutter-lg pb-gutter-md">
      <View className="flex-row items-center justify-between gap-gutter-sm">
        {/* Fundo claro: o "Vigia" da logo é cinza-escuro e sumiria no azul. */}
        <View className="rounded bg-light-surface-container-lowest px-gutter-sm py-gutter-xs">
          <Image
            source={require('@/assets/images/logo.png')}
            accessibilityLabel="PluVigia Pelotas"
            contentFit="contain"
            style={{ width: 96, height: 33 }}
          />
        </View>
        <ThemedText variant="mono" tone="none" className="text-light-on-primary-container">
          {horaMinuto(agora)}
        </ThemedText>
      </View>

      <View className="flex-row items-center justify-between gap-gutter-sm">
        <View
          accessibilityLabel={`Status: ${status.label}`}
          className="flex-row items-center gap-gutter-xs rounded border border-light-on-primary-container bg-light-primary-container px-gutter-sm py-gutter-xs">
          <Icon name={status.icon} className="text-label-md text-light-on-primary" />
          <ThemedText variant="label" tone="onPrimary">
            {status.label}
          </ThemedText>
        </View>
        {atualizadoEm ? (
          <ThemedText variant="labelSmall" tone="none" className="text-light-on-primary-container">
            Atualizado às {horaComH(atualizadoEm)}
          </ThemedText>
        ) : null}
      </View>
    </View>
  );
}
