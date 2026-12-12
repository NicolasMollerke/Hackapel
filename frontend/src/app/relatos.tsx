import { View } from 'react-native';

import { Icon } from '@/components/icon';
import { Screen } from '@/components/screen';
import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';

export default function RelatosScreen() {
  return (
    <Screen
      title="Relatos"
      subtitle="Relatos de moradores sobre ruas alagadas, pontos de resgate e a situação dos bairros.">
      <ThemedView surface="card" className="gap-gutter-sm p-gutter-lg">
        <View className="flex-row items-center gap-gutter-sm">
          <Icon name="campaign" className="text-headline-md text-light-primary" />
          <ThemedText variant="titleSmall">Em breve</ThemedText>
        </View>
        <ThemedText tone="muted">
          Você vai poder enviar fotos e relatos da sua rua, mesmo sem internet. Eles são enviados
          quando a conexão voltar.
        </ThemedText>
      </ThemedView>
    </Screen>
  );
}
