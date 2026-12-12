import { useEffect, useState } from 'react';
import { View } from 'react-native';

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

  const status =
    online === null
      ? { icon: 'sync' as const, label: 'Conectando' }
      : online
        ? { icon: 'cloud-done' as const, label: 'Online' }
        : { icon: 'cloud-off' as const, label: 'Offline' };

  return (
    <View
      accessibilityRole="header"
      className="z-30 gap-gutter-xs border-b-2 border-light-outline bg-light-primary px-gutter-lg pb-gutter-md pt-safe-offset-gutter-md web:pt-gutter-md">
      <View className="flex-row items-center justify-between gap-gutter-sm">
        <View className="flex-row items-center gap-gutter-sm">
          <Icon name="shield" className="text-headline-md text-light-on-primary" />
          <ThemedText variant="titleSmall" tone="onPrimary">
            Defesa Civil Pelotas
          </ThemedText>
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
