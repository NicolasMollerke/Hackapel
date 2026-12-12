import { useState } from 'react';
import { Pressable, StyleSheet } from 'react-native';

import { Screen } from '@/components/screen';
import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';
import { Spacing } from '@/constants/theme';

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
        style={({ pressed }) => [styles.button, pressed && styles.pressed]}>
        <ThemedText style={styles.buttonText}>PEDIR SOCORRO</ThemedText>
      </Pressable>

      {pressionado ? (
        <ThemedView type="backgroundElement" style={styles.card}>
          <ThemedText type="small" themeColor="textSecondary">
            Botão de teste: o envio da localização (POST /help-requests) e a fila offline serão
            implementados na próxima etapa.
          </ThemedText>
        </ThemedView>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  button: {
    alignSelf: 'center',
    width: 220,
    height: 220,
    borderRadius: 110,
    backgroundColor: '#D7263D',
    alignItems: 'center',
    justifyContent: 'center',
    marginVertical: Spacing.four,
  },
  pressed: {
    opacity: 0.8,
    transform: [{ scale: 0.97 }],
  },
  buttonText: {
    color: '#ffffff',
    fontSize: 22,
    fontWeight: 800,
    textAlign: 'center',
  },
  card: {
    padding: Spacing.four,
    borderRadius: Spacing.four,
  },
});
