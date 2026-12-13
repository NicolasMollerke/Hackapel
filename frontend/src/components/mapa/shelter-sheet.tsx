import { useState } from 'react';
import { Pressable, ScrollView, View } from 'react-native';

import { DemoBadge } from '@/components/demo-badge';
import { Icon } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';
import { useAbrigos } from '@/hooks/use-abrigos';
import { ordenarAbrigos, textoDistancia } from '@/lib/abrigos';
import { diaEHora } from '@/lib/formato';
import type { Coordenada } from '@/lib/geo';

/** Painel inferior de abrigos: fechado mostra o resumo; aberto, a lista. `posicao` é null sem permissão. */
export function ShelterSheet({ posicao }: { posicao: Coordenada | null }) {
  const { estado, atualizar } = useAbrigos();
  const [aberto, setAberto] = useState(false);
  const abrigos = estado.tipo === 'pronto' ? ordenarAbrigos(estado.abrigos, posicao) : [];
  const vagas = abrigos.reduce((soma, a) => soma + a.vagas, 0);

  const titulo =
    estado.tipo === 'carregando' ? 'Buscando abrigos'
    : estado.tipo === 'erro' ? (estado.semConexao ? 'Abrigos: sem conexão' : 'Abrigos: erro no servidor')
    : abrigos.length === 0 ? 'Nenhum abrigo aberto agora'
    : `${abrigos.length} ${abrigos.length === 1 ? 'abrigo aberto' : 'abrigos abertos'}, ${vagas} vagas`;
  const detalhe =
    estado.tipo === 'pronto' ? `${estado.offline ? 'Lista salva' : 'Lista atualizada'} ${diaEHora(estado.atualizadoEm)}`
    : estado.tipo === 'erro' ? 'Não há lista salva neste aparelho.'
    : 'Aguarde um momento.';

  return (
    <View
      accessibilityLabel="Abrigos"
      className="w-full gap-gutter-md border-t-2 border-light-outline bg-light-surface-container-lowest px-gutter-lg pb-safe-offset-gutter-lg pt-gutter-sm web:pb-gutter-lg">
      <Pressable
        onPress={() => (estado.tipo === 'erro' ? atualizar() : setAberto((v) => !v))}
        disabled={estado.tipo === 'pronto' && abrigos.length === 0}
        accessibilityRole="button"
        accessibilityLabel={`${titulo}. ${detalhe}`}
        accessibilityHint={estado.tipo === 'erro' ? 'Tenta buscar de novo' : 'Abre ou fecha a lista'}
        accessibilityState={{ expanded: aberto }}
        className="min-h-[56px] flex-row items-center gap-gutter-md">
        <View className="h-[56px] w-[56px] items-center justify-center rounded-full bg-light-surface-container">
          <Icon name="home-work" className="text-headline-md text-light-primary" />
        </View>
        <View className="flex-1 gap-gutter-xs">
          <ThemedText variant="title">{titulo}</ThemedText>
          <ThemedText tone="muted">{detalhe}</ThemedText>
        </View>
        {estado.tipo === 'erro' || abrigos.length > 0 ? (
          <Icon name={estado.tipo === 'erro' ? 'refresh' : aberto ? 'expand-more' : 'expand-less'} className="text-headline-md text-light-primary" />
        ) : null}
      </Pressable>

      {aberto && abrigos.length > 0 ? (
        <ScrollView className="max-h-52" contentContainerClassName="gap-gutter-md">
          {abrigos.map((a) => {
            const distancia = textoDistancia(a.distanciaKm);
            return (
              <View key={a.id} className="gap-gutter-xs rounded-md border-2 border-light-outline-variant p-gutter-md">
                {a.ficticio ? <DemoBadge /> : null}
                <ThemedText variant="titleSmall">{a.nome}</ThemedText>
                <ThemedText>
                  {a.vagas > 0 ? `${a.vagas} vagas de ${a.capacidade}` : 'Lotado'}
                  {distancia ? `, a ${distancia}` : ''}
                </ThemedText>
                <ThemedText tone="muted">{a.endereco}</ThemedText>
                <ThemedText tone="muted">
                  {a.acessivel ? 'Acessível' : 'Sem acessibilidade'}, {a.aceita_animais ? 'aceita animais' : 'não aceita animais'}
                </ThemedText>
                {a.recursos.length > 0 ? <ThemedText tone="muted">Tem {a.recursos.join(', ')}</ThemedText> : null}
                {a.necessidades.length > 0 ? <ThemedText tone="muted">Precisa de doação: {a.necessidades.join(', ')}</ThemedText> : null}
                <ThemedText variant="labelSmall" tone="muted">
                  Vagas informadas {diaEHora(new Date(a.atualizado_em))}
                </ThemedText>
              </View>
            );
          })}
        </ScrollView>
      ) : null}
    </View>
  );
}
