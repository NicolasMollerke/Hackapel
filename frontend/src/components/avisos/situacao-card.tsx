import { useRouter } from 'expo-router';
import { Pressable, View } from 'react-native';

import { DemoBadge } from '@/components/demo-badge';
import { Icon, type IconName } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';
import { ACOES } from '@/constants/acoes';
import type { PermissaoLocalizacao } from '@/hooks/use-localizacao';
import { decimalBR, diaEHora, nomeDaRegua } from '@/lib/formato';
import type { Situacao } from '@/services/api';

type SituacaoCardProps = {
  situacao: Situacao;
  permissao: PermissaoLocalizacao;
  temPosicao: boolean;
  /** O alerta que define a ação da região é de demonstração. */
  demonstracao: boolean;
};

type Visual = { icon: IconName; caixa: string; texto: string; linha1: string | null; titulo: string };

function visualDaSituacao(
  situacao: Situacao,
  permissao: PermissaoLocalizacao,
  temPosicao: boolean,
): Visual {
  const neutro = { caixa: 'bg-light-primary-container', texto: 'text-light-on-primary' };
  if (permissao === 'negada') {
    return { ...neutro, icon: 'location-off', linha1: null, titulo: 'Ative a localização para ver a situação da sua região' };
  }
  if (!temPosicao) {
    return { ...neutro, icon: 'place', linha1: null, titulo: 'Buscando sua localização...' };
  }
  const { microrregiao, acao } = situacao;
  if (!microrregiao) {
    return { ...neutro, icon: 'place', linha1: null, titulo: 'Você está fora das microrregiões de Pelotas' };
  }
  const linha1 = `Sua região: ${microrregiao.nome}`;
  if (acao) {
    const info = ACOES[acao];
    return { icon: info.icon, caixa: info.bg, texto: info.text, linha1, titulo: info.label };
  }
  return {
    icon: 'verified-user',
    caixa: 'bg-risk-normal',
    texto: 'text-on-risk-normal',
    linha1,
    titulo: 'Nenhum aviso para a sua região',
  };
}

/** Uma linha para a medição e outra para o mapa publicado, cada uma com a sua régua e o seu horário. */
function linhasDoCanal(canal: Situacao['canal']): string[] {
  const linhas: string[] = [];
  if (canal.nivel_atual_m !== null) {
    const hora = canal.medido_em ? ` ${diaEHora(new Date(canal.medido_em))}` : '';
    linhas.push(`Medido${nomeDaRegua(canal.referencia_atual)}: ${decimalBR(canal.nivel_atual_m)} m${hora}`);
  }
  if (canal.nivel_previsto_m !== null) {
    const quando = canal.alvo_em ? ` ${diaEHora(new Date(canal.alvo_em))}` : '';
    linhas.push(`Previsto${nomeDaRegua(canal.referencia_previsto)}: ${decimalBR(canal.nivel_previsto_m)} m${quando}`);
  }
  return linhas;
}

/** Cartão principal: situação da região do usuário + nível do Canal São Gonçalo. */
export function SituacaoCard({ situacao, permissao, temPosicao, demonstracao }: SituacaoCardProps) {
  const router = useRouter();
  const v = visualDaSituacao(situacao, permissao, temPosicao);
  const canal = linhasDoCanal(situacao.canal);
  const cota = situacao.canal.cota_atencao_m;

  return (
    <View
      accessibilityRole="summary"
      accessibilityLiveRegion="polite"
      className={`gap-gutter-md rounded-md border-2 border-light-outline p-gutter-lg ${v.caixa}`}>
      <View className="flex-row items-start gap-gutter-sm">
        <Icon name={v.icon} className={`text-headline-lg ${v.texto}`} />
        <View className="flex-1 gap-gutter-xs">
          {v.linha1 ? (
            <ThemedText variant="label" tone="none" className={v.texto}>
              {v.linha1}
            </ThemedText>
          ) : null}
          <ThemedText variant="headline" tone="none" className={v.texto}>
            {v.titulo}
          </ThemedText>
          {demonstracao ? <DemoBadge /> : null}
        </View>
      </View>

      <View className="gap-gutter-xs rounded bg-light-surface-container-lowest p-gutter-md">
        <ThemedText variant="titleSmall">Canal São Gonçalo</ThemedText>
        {canal.length === 0 ? <ThemedText tone="muted">Sem medição nem mapa publicado no momento</ThemedText> : null}
        {canal.map((linha) => (
          <ThemedText key={linha} variant="mono">
            {linha}
          </ThemedText>
        ))}
        {cota !== null ? (
          <ThemedText variant="label" tone="muted">
            Cota de atenção: {decimalBR(cota)} m
          </ThemedText>
        ) : null}
      </View>

      <Pressable
        onPress={() => router.push('/')}
        accessibilityRole="button"
        accessibilityLabel="Ver minha área no mapa"
        className="min-h-[56px] flex-row items-center justify-center gap-gutter-sm rounded bg-light-primary px-gutter-xl py-gutter-md active:bg-light-primary-container">
        <Icon name="map" className="text-headline-md text-light-on-primary" />
        <ThemedText variant="title" tone="onPrimary">
          Ver minha área no mapa
        </ThemedText>
      </Pressable>
    </View>
  );
}
