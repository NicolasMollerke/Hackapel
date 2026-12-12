import { StyleSheet } from 'react-native';

import { Screen } from '@/components/screen';
import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';
import { Spacing } from '@/constants/theme';

const CADASTROS = [
  { titulo: 'Desabrigados', descricao: 'Pessoas acolhidas e o abrigo onde estão.' },
  { titulo: 'Voluntários', descricao: 'Quem pode ajudar, em quê e quando.' },
  { titulo: 'Doações', descricao: 'Itens recebidos, estoque e destino.' },
];

export default function CadastrosScreen() {
  return (
    <Screen
      title="Cadastros"
      subtitle="Funcionam sem internet e sincronizam quando a conexão voltar.">
      {CADASTROS.map((item) => (
        <ThemedView key={item.titulo} type="backgroundElement" style={styles.card}>
          <ThemedText type="smallBold">{item.titulo}</ThemedText>
          <ThemedText type="small" themeColor="textSecondary">
            {item.descricao}
          </ThemedText>
        </ThemedView>
      ))}
    </Screen>
  );
}

const styles = StyleSheet.create({
  card: {
    gap: Spacing.one,
    padding: Spacing.four,
    borderRadius: Spacing.four,
  },
});
