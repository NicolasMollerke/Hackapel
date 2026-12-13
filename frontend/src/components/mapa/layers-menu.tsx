import { Pressable, View } from 'react-native';

import { Icon } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';

type LayersMenuProps = {
  aberto: boolean;
  onAlternar: () => void;
  mostrarPrevisao: boolean;
  onAlternarPrevisao: () => void;
};

// Camadas do protótipo que ainda não têm dados no backend.
const EM_BREVE = [
  'Áreas alagadas em 2024',
  'Terreno baixo (até 4 m)',
  'Abrigos',
  'UBS e hospitais',
  'Relatos de moradores',
];

/** Botão "Camadas" e o menu que liga/desliga a camada da previsão. */
export function LayersMenu({
  aberto,
  onAlternar,
  mostrarPrevisao,
  onAlternarPrevisao,
}: LayersMenuProps) {
  return (
    <>
      {aberto ? (
        <View
          accessibilityLabel="Camadas do mapa"
          className="w-64 gap-gutter-xs rounded-md border-2 border-light-outline bg-light-surface-container-lowest p-gutter-md">
          <View className="flex-row items-center justify-between gap-gutter-sm border-b border-light-outline-variant pb-gutter-xs">
            <ThemedText variant="titleSmall">Camadas do mapa</ThemedText>
            <Pressable
              onPress={onAlternar}
              accessibilityRole="button"
              accessibilityLabel="Fechar camadas"
              className="h-[56px] w-[56px] items-center justify-center rounded active:bg-light-surface-container-low">
              <Icon name="close" className="text-title-lg text-light-on-surface" />
            </Pressable>
          </View>

          <Pressable
            onPress={onAlternarPrevisao}
            accessibilityRole="checkbox"
            accessibilityLabel="Previsão atual"
            accessibilityState={{ checked: mostrarPrevisao }}
            className="min-h-[56px] flex-row items-center justify-between gap-gutter-sm rounded active:bg-light-surface-container-low">
            <ThemedText>Previsão atual</ThemedText>
            <Icon
              name={mostrarPrevisao ? 'check-box' : 'check-box-outline-blank'}
              className="text-headline-md text-light-primary"
            />
          </Pressable>

          {EM_BREVE.map((nome) => (
            <View
              key={nome}
              accessible
              accessibilityRole="checkbox"
              accessibilityLabel={`${nome}, em breve`}
              accessibilityState={{ checked: false, disabled: true }}
              className="min-h-[56px] flex-row items-center justify-between gap-gutter-sm opacity-50">
              <View className="flex-1">
                <ThemedText>{nome}</ThemedText>
                <ThemedText variant="labelSmall" tone="muted">
                  em breve
                </ThemedText>
              </View>
              <Icon name="check-box-outline-blank" className="text-headline-md text-light-outline" />
            </View>
          ))}
        </View>
      ) : null}

      <Pressable
        onPress={onAlternar}
        accessibilityRole="button"
        accessibilityLabel="Camadas do mapa"
        accessibilityState={{ expanded: aberto }}
        className="min-h-[56px] flex-row items-center gap-gutter-xs rounded border-2 border-light-outline bg-light-surface-container-lowest px-gutter-md py-gutter-sm active:bg-light-surface-container-low">
        <Icon name="layers" className="text-title-lg text-light-primary" />
        <ThemedText variant="label" tone="primary">
          Camadas
        </ThemedText>
      </Pressable>
    </>
  );
}
