import { Pressable, View } from 'react-native';

import { Icon, type IconName } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';
import { NOME_TIPO } from '@/constants/tipos-ocorrencia';
import { diaEHora } from '@/lib/formato';
import { TEXTO_ESTADO, TEXTO_FALHA_ENVIO, type EstadoPedido, type Pedido } from '@/lib/pedidos';

const ICONE: Record<EstadoPedido, IconName> = {
  pendente: 'schedule-send',
  recusado: 'error-outline',
  recebida: 'mark-email-read',
  em_atendimento: 'support-agent',
  atendida: 'check-circle',
  encerrada: 'cancel',
};

/** Os registros feitos neste aparelho, dizendo o que ainda não saiu e o que o servidor confirmou. */
export function ListaPedidos({ pedidos, onTentar }: { pedidos: Pedido[]; onTentar: () => void }) {
  if (pedidos.length === 0) return null;
  return (
    <View accessibilityLiveRegion="polite" className="gap-gutter-md">
      <ThemedText variant="title">Enviados deste aparelho</ThemedText>
      {pedidos.map((p) => {
        const { titulo, texto } = TEXTO_ESTADO[p.estado];
        return (
          <View
            key={p.envio.chave_cliente}
            className="gap-gutter-sm rounded-md border-2 border-light-outline bg-light-surface-container-lowest p-gutter-lg">
            <View className="flex-row items-center gap-gutter-sm">
              <Icon name={ICONE[p.estado]} className="text-headline-md text-light-primary" />
              <ThemedText variant="titleSmall" className="flex-1">
                {titulo}
              </ThemedText>
            </View>
            <ThemedText>
              {NOME_TIPO[p.envio.tipo]}, feito {diaEHora(new Date(p.envio.criada_em))}
              {p.protocolo ? `, número ${p.protocolo}` : ''}
            </ThemedText>
            <ThemedText tone="muted">
              {p.falha ? `${TEXTO_FALHA_ENVIO[p.falha]} ` : ''}
              {texto}
            </ThemedText>
            {p.estado === 'pendente' ? (
              <Pressable
                onPress={onTentar}
                accessibilityRole="button"
                accessibilityLabel="Tentar enviar agora"
                className="min-h-[56px] items-center justify-center rounded border-2 border-light-outline px-gutter-md active:bg-light-surface-container-low">
                <ThemedText variant="titleSmall" tone="primary">
                  Tentar agora
                </ThemedText>
              </Pressable>
            ) : null}
          </View>
        );
      })}
    </View>
  );
}
