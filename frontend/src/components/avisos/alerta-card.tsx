import { View } from 'react-native';

import { DemoBadge } from '@/components/demo-badge';
import { Icon } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';
import { ACOES } from '@/constants/acoes';
import { TIPOS_ALERTA } from '@/constants/tipos-alerta';
import { horaMinuto } from '@/lib/formato';
import type { Alerta } from '@/services/api';

const MAX_REGIOES = 4;

/** "A, B, C, D e mais 3" */
function nomesDasRegioes(alerta: Alerta): string | null {
  const nomes = alerta.microrregioes.map((m) => m.nome);
  if (nomes.length === 0) return null;
  const visiveis = nomes.slice(0, MAX_REGIOES).join(', ');
  const resto = nomes.length - MAX_REGIOES;
  return resto > 0 ? `${visiveis} e mais ${resto}` : visiveis;
}

/** Um alerta em vigor: ação (ou tipo), horário, título, regiões, mensagem e abrigo. */
export function AlertaCard({ alerta }: { alerta: Alerta }) {
  const acao = alerta.acao_mais_grave ? ACOES[alerta.acao_mais_grave] : null;
  const tipo = TIPOS_ALERTA[alerta.tipo];
  const regioes = nomesDasRegioes(alerta);

  return (
    <View className="gap-gutter-sm rounded-md border-2 border-light-outline bg-light-surface-container-lowest p-gutter-lg">
      <View className="flex-row items-center justify-between gap-gutter-sm">
        <View
          accessibilityRole="text"
          className={`flex-row items-center gap-gutter-xs rounded-full px-gutter-sm py-gutter-xs ${
            acao ? acao.bg : 'bg-light-surface-container'
          }`}>
          <Icon
            name={acao ? acao.icon : tipo.icon}
            className={`text-label-md ${acao ? acao.text : 'text-light-primary'}`}
          />
          <ThemedText
            variant="labelSmall"
            tone="none"
            className={acao ? acao.text : 'text-light-primary'}>
            {acao ? acao.label : tipo.label}
          </ThemedText>
        </View>
        <ThemedText variant="mono" tone="muted" accessibilityLabel={`Publicado às ${horaMinuto(new Date(alerta.publicado_em))}`}>
          {horaMinuto(new Date(alerta.publicado_em))}
        </ThemedText>
      </View>

      {alerta.origem === 'demonstracao' ? <DemoBadge /> : null}

      <ThemedText variant="title">{alerta.titulo}</ThemedText>
      {regioes ? (
        <ThemedText variant="label" tone="muted">
          {regioes}
        </ThemedText>
      ) : null}
      <ThemedText>{alerta.mensagem}</ThemedText>
      {alerta.abrigo_indicado ? (
        <ThemedText variant="label" tone="primary">
          Abrigo indicado: {alerta.abrigo_indicado}
        </ThemedText>
      ) : null}
    </View>
  );
}
