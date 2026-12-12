import { useState } from 'react';
import { Pressable } from 'react-native';

import { Screen } from '@/components/screen';
import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';

export default function SocorroScreen() {
  const [pressionado, setPressionado] = useState(false);

  return (
    <Screen
      title="Socorro"
      subtitle="Envia sua localização para as autoridades. Sem sinal, o pedido fica guardado e é enviado quando a conexão voltar.">
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Pedir socorro"
        onPress={() => setPressionado(true)}
        className="my-gutter-xl h-56 w-56 items-center justify-center self-center rounded-full border-2 border-light-outline bg-risk-evacuate active:scale-95 active:opacity-80">
        <ThemedText variant="headline" tone="none" className="text-center text-on-risk-evacuate">
          PEDIR SOCORRO
        </ThemedText>
      </Pressable>

      {pressionado ? (
        <ThemedView surface="card" className="p-gutter-lg">
          <ThemedText tone="muted">
            Botão de teste: o envio da localização (POST /help-requests) e a fila offline serão
            implementados na próxima etapa.
          </ThemedText>
        </ThemedView>
      ) : null}
    </Screen>
  );
}
