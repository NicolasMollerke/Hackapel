import { Linking, View } from 'react-native';

import { BotaoGrande } from '@/components/acessivel/botao-grande';
import { Ouvir } from '@/components/acessivel/ouvir';
import { TelaCheia } from '@/components/acessivel/tela-cheia';
import { Icon } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';
import { DEMONSTRACAO_SIMPLES, depoisDoSocorro } from '@/lib/acessivel';
import type { Pedido } from '@/lib/pedidos';

const ligar = (numero: string) => void Linking.openURL(`tel:${numero}`).catch(() => {});

/** Depois do SOS no modo acessível: o que aconteceu com o pedido, em tela cheia. */
export function DepoisDoSocorro({ p, aviso, aberta, onFechar }: { p: Pedido | null; aviso: string | null; aberta: boolean; onFechar: () => void }) {
  if (!p) return null;
  const { titulo, frase, chegou } = depoisDoSocorro(p.estado, p.envio.toques ?? 1);
  return (
    <TelaCheia aberta={aberta} onFechar={onFechar}>
      <View accessibilityLiveRegion="assertive" className="gap-gutter-lg">
        <Icon name={chegou ? 'check-circle' : 'schedule-send'} className="text-display-lg text-light-primary" />
        <ThemedText variant="headline" accessibilityRole="header">{titulo}</ThemedText>
        {p.protocolo ? <ThemedText variant="title">Número do pedido: {p.protocolo}</ThemedText> : null}
        <ThemedText>{frase}</ThemedText>
        {aviso ? <ThemedText>{aviso}</ThemedText> : null}
        <View className="flex-row items-start gap-gutter-md rounded-md border-2 border-risk-attention bg-risk-attention-container p-gutter-lg">
          <Icon name="science" className="text-headline-lg text-on-risk-attention-container" />
          <ThemedText tone="none" className="flex-1 text-on-risk-attention-container">{DEMONSTRACAO_SIMPLES}</ThemedText>
        </View>
      </View>
      <View className="gap-gutter-lg">
        <BotaoGrande icon="call" cor="forte" texto="Ligar 199, Defesa Civil" rotulo="Ligar para a Defesa Civil, 1 9 9" onPress={() => ligar('199')} />
        <BotaoGrande icon="call" cor="forte" texto="Ligar 193, Bombeiros" rotulo="Ligar para os Bombeiros, 1 9 3" onPress={() => ligar('193')} />
        <Ouvir texto={`${titulo}. ${frase} ${DEMONSTRACAO_SIMPLES.replace('199', '1 9 9').replace('193', '1 9 3')}`} />
      </View>
    </TelaCheia>
  );
}
