import { useMemo } from 'react';
import { View } from 'react-native';

import { Icon, type IconName } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';
import { ACOES } from '@/constants/acoes';
import { decimalBR, diaEHora, nomeDaRegua } from '@/lib/formato';
import { acaoNoPonto, type Coordenada } from '@/lib/geo';
import type { PermissaoLocalizacao } from '@/hooks/use-localizacao';
import type { AreaFeature, PublicacaoMapa } from '@/services/api';

type RiskBannerProps = {
  publicacao: PublicacaoMapa;
  areas: AreaFeature[];
  permissao: PermissaoLocalizacao;
  posicao: Coordenada | null;
};

type Situacao = { titulo: string | null; icon: IconName; caixa: string; texto: string };

/** Cartão no topo do mapa: situação do usuário + nível previsto do Canal São Gonçalo. */
export function RiskBanner({ publicacao, areas, permissao, posicao }: RiskBannerProps) {
  const alvo = publicacao.alvo_em ? ` ${diaEHora(new Date(publicacao.alvo_em))}` : '';
  const nivel = `Canal São Gonçalo${nomeDaRegua(publicacao.referencia)}: ${
    publicacao.nivel_m === null ? 'nível não informado' : `${decimalBR(publicacao.nivel_m)} m`
  } previsto${alvo}`;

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
      titulo: 'Você está fora das áreas deste mapa',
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
      <ThemedText variant="labelSmall" tone="none" className={situacao.texto}>
        {publicacao.nome_cenario} · publicado {diaEHora(new Date(publicacao.publicada_em))}, vale até{' '}
        {diaEHora(new Date(publicacao.valida_ate)).replace(/^(em|às) /, '')}
      </ThemedText>
    </View>
  );
}
