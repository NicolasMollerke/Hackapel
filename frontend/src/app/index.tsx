import { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import { Screen } from '@/components/screen';
import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';
import { Spacing } from '@/constants/theme';
import { API_URL, getHealth } from '@/services/api';

type Status = 'carregando' | 'ok' | 'erro';

const STATUS_INFO: Record<Status, { label: string; color: string }> = {
  carregando: { label: 'Conectando à API...', color: '#F5A524' },
  ok: { label: 'API conectada', color: '#17C964' },
  erro: { label: 'Sem conexão com a API', color: '#F31260' },
};

export default function InicioScreen() {
  const [status, setStatus] = useState<Status>('carregando');

  useEffect(() => {
    getHealth()
      .then((data) => setStatus(data.status === 'ok' ? 'ok' : 'erro'))
      .catch(() => setStatus('erro'));
  }, []);

  const info = STATUS_INFO[status];

  return (
    <Screen
      title="Alertas"
      subtitle="Avisos da Defesa Civil e previsões validadas aparecerão aqui.">
      <ThemedView type="backgroundElement" style={styles.card}>
        <ThemedText type="smallBold">Servidor</ThemedText>
        <View style={styles.row}>
          <View style={[styles.dot, { backgroundColor: info.color }]} />
          <ThemedText>{info.label}</ThemedText>
        </View>
        <ThemedText type="small" themeColor="textSecondary">
          {API_URL}
        </ThemedText>
      </ThemedView>

      <ThemedView type="backgroundElement" style={styles.card}>
        <ThemedText type="smallBold">Nenhum alerta ativo</ThemedText>
        <ThemedText type="small" themeColor="textSecondary">
          Quando houver um alerta aprovado, ele aparece aqui com o nível previsto e o abrigo mais
          próximo.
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
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.two,
  },
  dot: {
    width: 10,
    height: 10,
    borderRadius: 5,
  },
});
