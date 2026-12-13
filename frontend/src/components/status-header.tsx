import { Image } from 'expo-image';
import { useEffect, useState } from 'react';
import { View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Icon } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';
import { diaEHora, horaMinuto } from '@/lib/formato';

type StatusHeaderProps = {
  /** null enquanto conecta. */
  online: boolean | null;
  /** Última sincronização com o servidor (não é a hora da medição nem da previsão). */
  atualizadoEm: Date | null;
  /** Horário dos dados mostrados, ex.: "Previsão emitida em 12/12 às 21h22". */
  dadosDe?: string | null;
};

function useHoraAtual() {
  const [agora, setAgora] = useState(() => new Date());
  useEffect(() => {
    const timer = setInterval(() => setAgora(new Date()), 30_000);
    return () => clearInterval(timer);
  }, []);
  return agora;
}

/**
 * Topo institucional. Separa três horários: o do aparelho ("Agora"), o da última sincronização
 * e o dos dados (medição ou emissão): o relógio não diz a idade da previsão.
 */
export function StatusHeader({ online, atualizadoEm, dadosDe }: StatusHeaderProps) {
  const agora = useHoraAtual();
  // Altura da barra de status/notch: o topo começa abaixo dela (12 = gutter-md).
  const { top } = useSafeAreaInsets();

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
      className="z-30 gap-gutter-xs border-b-2 border-light-outline-variant bg-light-surface-container-lowest px-gutter-lg pb-gutter-md">
      <View className="flex-row items-center justify-between gap-gutter-sm">
        <Image
          source={require('@/assets/images/logo.png')}
          accessibilityLabel="PluVigia Pelotas"
          contentFit="contain"
          style={{ width: 117, height: 40 }}
        />
        <ThemedText
          variant="mono"
          tone="muted"
          maxFontSizeMultiplier={1.6}
          accessibilityLabel={`Hora do aparelho: ${horaMinuto(agora)}`}>
          Agora {horaMinuto(agora)}
        </ThemedText>
      </View>

      <View className="flex-row flex-wrap items-center justify-between gap-gutter-sm">
        <View
          accessibilityLabel={`Status: ${status.label}`}
          className="flex-row items-center gap-gutter-xs rounded border border-light-outline-variant bg-light-surface-container-low px-gutter-sm py-gutter-xs">
          <Icon name={status.icon} className="text-label-md text-light-primary" />
          <ThemedText variant="label" tone="none" className="text-light-primary">
            {status.label}
          </ThemedText>
        </View>
        {atualizadoEm ? (
          <ThemedText variant="labelSmall" tone="muted">
            Sincronizado {diaEHora(atualizadoEm, agora)}
          </ThemedText>
        ) : null}
      </View>
      {dadosDe ? (
        <ThemedText variant="labelSmall" tone="muted">
          {dadosDe}
        </ThemedText>
      ) : null}
    </View>
  );
}
