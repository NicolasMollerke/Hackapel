import { StyleSheet } from 'react-native';

import { Screen } from '@/components/screen';
import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';
import { Spacing } from '@/constants/theme';

export default function AbrigosScreen() {
  return (
    <Screen title="Abrigos" subtitle="Abrigos disponíveis, lotação e distância até você.">
      <ThemedView type="backgroundElement" style={styles.card}>
        <ThemedText type="smallBold">Lista em construção</ThemedText>
        <ThemedText type="small" themeColor="textSecondary">
          Os abrigos virão da rota GET /shelters do backend.
        </ThemedText>
      </ThemedView>
    </Screen>
  );
}

const styles = StyleSheet.create({
  card: {
    gap: Spacing.two,
    padding: Spacing.four,
    borderRadius: Spacing.four,
  },
});
