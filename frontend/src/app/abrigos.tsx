import { Screen } from '@/components/screen';
import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';

export default function AbrigosScreen() {
  return (
    <Screen title="Abrigos" subtitle="Abrigos disponíveis, lotação e distância até você.">
      <ThemedView surface="card" className="gap-gutter-sm p-gutter-lg">
        <ThemedText variant="titleSmall">Lista em construção</ThemedText>
        <ThemedText tone="muted">Os abrigos virão da rota GET /shelters do backend.</ThemedText>
      </ThemedView>
    </Screen>
  );
}
