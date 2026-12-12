import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { Screen } from '@/components/screen';
import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';
import { API_URL, getHealth } from '@/services/api';

type Status = 'carregando' | 'ok' | 'erro';

const STATUS_INFO: Record<Status, { label: string; dotClass: string }> = {
  carregando: { label: 'Conectando à API...', dotClass: 'bg-risk-attention' },
  ok: { label: 'API conectada', dotClass: 'bg-risk-normal' },
  erro: { label: 'Sem conexão com a API', dotClass: 'bg-risk-evacuate' },
};

export default function AlertasScreen() {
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
      <ThemedView surface="card" className="gap-gutter-sm p-gutter-lg">
        <ThemedText variant="titleSmall">Servidor</ThemedText>
        <View className="flex-row items-center gap-gutter-sm">
          <View className={`h-3 w-3 rounded-full ${info.dotClass}`} />
          <ThemedText>{info.label}</ThemedText>
        </View>
        <ThemedText variant="mono" tone="muted">
          {API_URL}
        </ThemedText>
      </ThemedView>

      <ThemedView surface="card" className="gap-gutter-sm p-gutter-lg">
        <ThemedText variant="titleSmall">Nenhum alerta ativo</ThemedText>
        <ThemedText tone="muted">
          Quando houver um alerta aprovado, ele aparece aqui com o nível previsto e o abrigo mais
          próximo.
        </ThemedText>
      </ThemedView>
    </Screen>
  );
}
