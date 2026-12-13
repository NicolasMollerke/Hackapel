import { Pressable, View } from 'react-native';

import { Icon } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';
import { escolherModo, useModoAcessivel } from '@/hooks/use-modo-acessivel';

/** Liga e desliga o modo acessível. No primeiro acesso, explica e pergunta. */
export function InterruptorAcessivel() {
  const { ativo, oferecer, sozinho } = useModoAcessivel();
  if (oferecer && !ativo) {
    return (
      <View className="gap-gutter-sm border-b-2 border-light-outline-variant bg-light-surface-container px-gutter-lg py-gutter-md">
        <ThemedText variant="title">Prefere letras maiores e botões grandes?</ThemedText>
        <View className="flex-row flex-wrap gap-gutter-sm">
          <Pressable
            onPress={() => escolherModo(true)}
            accessibilityRole="button"
            accessibilityLabel="Ligar o modo acessível"
            className="min-h-[56px] grow items-center justify-center rounded bg-light-primary px-gutter-lg py-gutter-sm active:bg-light-primary-container">
            <ThemedText variant="title" tone="onPrimary">Sim, ligar</ThemedText>
          </Pressable>
          <Pressable
            onPress={() => escolherModo(false)}
            accessibilityRole="button"
            accessibilityLabel="Agora não. Dá para ligar depois no topo do mapa"
            className="min-h-[56px] grow items-center justify-center rounded border-2 border-light-outline bg-light-surface-container-lowest px-gutter-lg py-gutter-sm">
            <ThemedText variant="title" tone="primary">Agora não</ThemedText>
          </Pressable>
        </View>
      </View>
    );
  }
  return (
    <View className="border-b-2 border-light-outline-variant bg-light-surface-container-lowest px-gutter-lg">
      <Pressable
        onPress={() => escolherModo(!ativo)}
        accessibilityRole="switch"
        accessibilityLabel="Modo acessível: letras maiores e botões grandes"
        accessibilityState={{ checked: ativo }}
        aria-checked={ativo}
        className="min-h-[56px] flex-row flex-wrap items-center gap-gutter-sm py-gutter-xs">
        <Icon name="accessibility-new" className="text-headline-md text-light-primary" />
        <ThemedText variant="label" className="grow">Modo acessível</ThemedText>
        <Icon name={ativo ? 'toggle-on' : 'toggle-off'} className="text-display-lg text-light-primary" />
        <ThemedText variant="label">{ativo ? 'Ligado' : 'Desligado'}</ThemedText>
      </Pressable>
      {sozinho ? <ThemedText className="pb-gutter-sm">Ligou sozinho por causa dos ajustes do seu celular.</ThemedText> : null}
    </View>
  );
}
