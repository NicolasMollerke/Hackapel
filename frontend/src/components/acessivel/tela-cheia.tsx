import type { ReactNode } from 'react';
import { Modal, ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { BotaoGrande } from '@/components/acessivel/botao-grande';
import { useModoAcessivel } from '@/hooks/use-modo-acessivel';

/** Uma mensagem por vez, ocupando a tela toda, com rolagem para a fonte máxima. */
export function TelaCheia({ aberta, onFechar, children }: { aberta: boolean; onFechar: () => void; children: ReactNode }) {
  const { top, bottom } = useSafeAreaInsets();
  const { menosMovimento } = useModoAcessivel();
  return (
    <Modal visible={aberta} onRequestClose={onFechar} animationType={menosMovimento ? 'none' : 'fade'}>
      <View accessibilityViewIsModal className="flex-1 bg-light-surface-container-lowest">
        <ScrollView contentContainerStyle={{ paddingTop: top + 24, paddingBottom: bottom + 24 }} contentContainerClassName="grow gap-gutter-xl px-page-margin">
          {children}
          <BotaoGrande icon="arrow-back" texto="Voltar" onPress={onFechar} />
        </ScrollView>
      </View>
    </Modal>
  );
}
