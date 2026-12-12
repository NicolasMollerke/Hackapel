import { ActivityIndicator, Pressable, View } from 'react-native';

import { Icon, type IconName } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';
import { colors } from '@/constants/design-tokens';

type MapStatusProps =
  | { tipo: 'carregando' }
  | { tipo: 'erro' | 'sem-previsao'; onTentarDeNovo: () => void };

const MENSAGENS: Record<'erro' | 'sem-previsao', { icon: IconName; titulo: string; texto: string }> =
  {
    erro: {
      icon: 'wifi-off',
      titulo: 'Sem conexão com o servidor',
      texto: 'Não foi possível baixar a previsão e não há mapa salvo neste aparelho.',
    },
    'sem-previsao': {
      icon: 'event-busy',
      titulo: 'Nenhuma previsão publicada',
      texto: 'Quando a Defesa Civil publicar uma previsão, as áreas de risco aparecem aqui.',
    },
  };

/** Estados do mapa sem dados: carregando, erro de conexão e sem previsão. */
export function MapStatus(props: MapStatusProps) {
  if (props.tipo === 'carregando') {
    return (
      <View
        accessibilityLiveRegion="polite"
        className="flex-row items-center gap-gutter-md rounded-md border-2 border-light-outline bg-light-surface-container-lowest p-gutter-lg">
        {/* ActivityIndicator não aceita className para a cor: token em JS. */}
        <ActivityIndicator size="large" color={colors['light-primary']} />
        <ThemedText variant="titleSmall">Carregando a previsão...</ThemedText>
      </View>
    );
  }

  const msg = MENSAGENS[props.tipo];
  return (
    <View
      accessibilityLiveRegion="polite"
      className="gap-gutter-md rounded-md border-2 border-light-outline bg-light-surface-container-lowest p-gutter-lg">
      <View className="flex-row items-center gap-gutter-sm">
        <Icon name={msg.icon} className="text-headline-md text-light-on-surface" />
        <ThemedText variant="title" className="flex-1">
          {msg.titulo}
        </ThemedText>
      </View>
      <ThemedText tone="muted">{msg.texto}</ThemedText>
      <Pressable
        onPress={props.onTentarDeNovo}
        accessibilityRole="button"
        accessibilityLabel="Tentar de novo"
        className="min-h-[52px] flex-row items-center justify-center gap-gutter-sm rounded bg-light-primary px-gutter-xl py-gutter-md active:bg-light-primary-container">
        <Icon name="refresh" className="text-headline-md text-light-on-primary" />
        <ThemedText variant="title" tone="onPrimary">
          Tentar de novo
        </ThemedText>
      </Pressable>
    </View>
  );
}
