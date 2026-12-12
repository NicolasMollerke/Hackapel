import { useMemo } from 'react';
import { View } from 'react-native';

import { Icon, type IconName } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';
import { ACOES } from '@/constants/acoes';
import { diasDoHorizonte, decimalBR } from '@/lib/formato';
import { acaoNoPonto, type Coordenada } from '@/lib/geo';
import type { PermissaoLocalizacao } from '@/hooks/use-localizacao';
import type { AreaFeature, Previsao } from '@/services/api';

type RiskBannerProps = {
  previsao: Previsao;
  areas: AreaFeature[];
  validada: boolean;
  permissao: PermissaoLocalizacao;
  posicao: Coordenada | null;
};

type Situacao = { titulo: string | null; icon: IconName; caixa: string; texto: string };

/** Cartão no topo do mapa: situação do usuário + nível previsto do Canal São Gonçalo. */
export function RiskBanner({ previsao, areas, validada, permissao, posicao }: RiskBannerProps) {
  const nivel = `Canal São Gonçalo: ${decimalBR(previsao.nivel_canal_m)} m em ${diasDoHorizonte(
    previsao.horizonte_horas,
  )}`;

  const situacao = useMemo<Situacao>(() => {
    // Sem permissão (ou ainda sem posição): mostra só o nível previsto.
    if (permissao !== 'concedida' || !posicao) {
      return {
        titulo: null,
        icon: 'water',
        caixa: 'bg-light-primary-container',
        texto: 'text-light-on-primary',
      };
    }
    const acao = acaoNoPonto(posicao, areas);
    if (acao) {
      const info = ACOES[acao];
      return {
        titulo: `Você está numa área de risco – ${info.label}`,
        icon: info.icon,
        caixa: info.bg,
        texto: info.text,
      };
    }
    return {
      titulo: 'Você está fora da área de risco',
      icon: 'verified-user',
      caixa: 'bg-risk-normal',
      texto: 'text-on-risk-normal',
    };
  }, [permissao, posicao, areas]);

  return (
    <View
      accessibilityRole="summary"
      accessibilityLiveRegion="polite"
      className={`w-full gap-gutter-xs rounded-md border-2 border-light-surface-container-lowest px-gutter-md py-gutter-sm ${situacao.caixa}`}>
      <View className="flex-row items-start gap-gutter-sm">
        <Icon name={situacao.icon} className={`text-headline-md ${situacao.texto}`} />
        <ThemedText variant="titleSmall" tone="none" className={`flex-1 ${situacao.texto}`}>
          {situacao.titulo ?? nivel}
        </ThemedText>
      </View>
      {situacao.titulo ? (
        <ThemedText variant="label" tone="none" className={situacao.texto}>
          {nivel}
        </ThemedText>
      ) : null}
      {!validada ? (
        <View className="flex-row items-center gap-gutter-xs self-start rounded bg-risk-attention-container px-gutter-sm py-gutter-xs">
          <Icon name="info" className="text-label-md text-on-risk-attention-container" />
          <ThemedText variant="label" tone="none" className="text-on-risk-attention-container">
            Previsão ainda não validada pela Defesa Civil
          </ThemedText>
        </View>
      ) : null}
    </View>
  );
}
