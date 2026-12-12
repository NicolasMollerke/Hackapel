import { Screen } from '@/components/screen';
import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';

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
        <ThemedView key={item.titulo} surface="card" className="gap-gutter-xs p-gutter-lg">
          <ThemedText variant="titleSmall">{item.titulo}</ThemedText>
          <ThemedText tone="muted">{item.descricao}</ThemedText>
        </ThemedView>
      ))}
    </Screen>
  );
}
