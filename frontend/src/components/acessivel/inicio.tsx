import { Image } from 'expo-image';
import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { Linking, ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { BotaoGrande } from '@/components/acessivel/botao-grande';
import { InterruptorAcessivel } from '@/components/acessivel/interruptor';
import { Ouvir } from '@/components/acessivel/ouvir';
import { TelaCheia } from '@/components/acessivel/tela-cheia';
import { DemoBadge } from '@/components/demo-badge';
import { Icon, type IconName } from '@/components/icon';
import { ThemedText } from '@/components/themed-text';
import { useAbrigos } from '@/hooks/use-abrigos';
import { useAvisos } from '@/hooks/use-avisos';
import { useLocalizacao } from '@/hooks/use-localizacao';
import { usePrevisaoMapa } from '@/hooks/use-previsao-mapa';
import { ordenarAbrigos, textoDistancia, type AbrigoNaLista } from '@/lib/abrigos';
import { haQuanto, situacaoSimples, textoFalado, type Nivel } from '@/lib/acessivel';
import { acaoNoPonto } from '@/lib/geo';

// Cor, ícone e palavra juntos: ninguém depende só da cor.
const VISUAL: Record<Nivel, { icon: IconName; caixa: string; texto: string }> = {
  sem_risco: { icon: 'verified-user', caixa: 'bg-risk-normal', texto: 'text-on-risk-normal' },
  atencao: { icon: 'warning', caixa: 'bg-risk-attention', texto: 'text-on-risk-attention' },
  saia: { icon: 'directions-run', caixa: 'bg-risk-evacuate', texto: 'text-on-risk-evacuate' },
  sem_resposta: { icon: 'help-outline', caixa: 'bg-light-primary', texto: 'text-light-on-primary' },
  buscando: { icon: 'sync', caixa: 'bg-light-primary', texto: 'text-light-on-primary' },
};

/** Tela inicial do modo acessível: a situação, o que fazer e três botões. */
export function InicioAcessivel({ onVerMapa }: { onVerMapa: () => void }) {
  const router = useRouter();
  const { top } = useSafeAreaInsets();
  const { permissao, posicao } = useLocalizacao();
  const { estado, atualizar } = useAvisos(posicao);
  const { estado: mapa } = usePrevisaoMapa();
  const { estado: abrigos, atualizar: buscarAbrigos } = useAbrigos();
  const [verMais, setVerMais] = useState(false);
  const [verAbrigo, setVerAbrigo] = useState(false);
  const [agora, setAgora] = useState(() => new Date());
  useEffect(() => {
    const t = setInterval(() => setAgora(new Date()), 30_000);
    return () => clearInterval(t);
  }, []);

  const pronto = estado.tipo === 'pronto' ? estado : null;
  const regiao = pronto?.situacao.microrregiao ?? null;
  const alerta = pronto?.alertas.find((a) => a.id === pronto.situacao.alerta_id);
  const s = situacaoSimples({
    avisos: estado.tipo === 'erro' ? (estado.semConexao ? 'sem-conexao' : 'servidor') : estado.tipo,
    antigos: !!pronto?.offline,
    local: permissao === 'negada' ? 'sem-permissao' : !posicao ? 'buscando' : regiao ? 'ok' : 'fora',
    acao: pronto?.situacao.acao ?? null,
    noMapa: mapa.tipo === 'pronto' && !!posicao && acaoNoPonto(posicao, mapa.areas.features) !== null,
    avisosEmPelotas: pronto?.alertas.length ?? 0,
  });
  const v = VISUAL[s.nivel];
  const atualizado = pronto ? haQuanto(pronto.atualizadoEm, agora) : null;
  const proximo = abrigos.tipo === 'pronto' ? (ordenarAbrigos(abrigos.abrigos, posicao)[0] ?? null) : null;

  return (
    <ScrollView className="flex-1 bg-light-surface-container-lowest" contentContainerStyle={{ paddingTop: top + 12 }} contentContainerClassName="pb-section">
      <View className="px-gutter-lg pb-gutter-sm">
        <Image source={require('@/assets/images/logo.png')} accessibilityLabel="PluVigia Pelotas" contentFit="contain" style={{ width: 140, height: 48 }} />
      </View>
      <InterruptorAcessivel />

      <View className="w-full max-w-3xl gap-gutter-xl self-center px-page-margin pt-gutter-xl">
        <View
          accessible
          accessibilityRole="summary"
          accessibilityLiveRegion="polite"
          accessibilityLabel={textoFalado(s, regiao?.nome ?? null, atualizado)}
          className={`gap-gutter-md rounded-lg border-2 border-light-on-surface p-gutter-xl ${v.caixa}`}>
          <ThemedText variant="titleSmall" tone="none" className={v.texto}>Sua região{regiao ? `, ${regiao.nome}` : ''}:</ThemedText>
          <View className="flex-row flex-wrap items-center gap-gutter-md">
            <Icon name={v.icon} className={`text-display-lg ${v.texto}`} />
            <ThemedText variant="headline" tone="none" className={`shrink ${v.texto}`}>{s.titulo}</ThemedText>
          </View>
          <ThemedText tone="none" className={v.texto}>{s.frase}</ThemedText>
          {alerta?.origem === 'demonstracao' ? <DemoBadge /> : null}
          {atualizado ? <ThemedText tone="none" className={v.texto}>Atualizado {atualizado}</ThemedText> : null}
        </View>
        <Ouvir texto={textoFalado(s, regiao?.nome ?? null, atualizado)} />

        <View className="gap-gutter-lg">
          <BotaoGrande icon="sos" cor="socorro" texto="Pedir socorro" dica="Abre a tela do pedido de socorro" onPress={() => router.push('/socorro')} />
          <BotaoGrande icon="call" cor="forte" texto="Ligar 199 (Defesa Civil)" rotulo="Ligar para a Defesa Civil, 1 9 9" onPress={() => void Linking.openURL('tel:199').catch(() => {})} />
          <BotaoGrande icon="home-work" cor="forte" texto="Abrigo mais próximo" onPress={() => setVerAbrigo(true)} />
        </View>

        <BotaoGrande icon={verMais ? 'expand-less' : 'expand-more'} texto={verMais ? 'Ver menos' : 'Ver mais'} aberto={verMais} onPress={() => setVerMais((x) => !x)} />
        {verMais ? (
          <View className="gap-gutter-lg">
            <ThemedText variant="title">
              {!pronto ? 'Avisos ainda não carregados' : pronto.alertas.length === 0 ? 'Nenhum aviso em Pelotas agora' : `${pronto.alertas.length} ${pronto.alertas.length === 1 ? 'aviso' : 'avisos'} em Pelotas agora`}
            </ThemedText>
            <BotaoGrande icon="notifications-active" texto="Ler os avisos" onPress={() => router.push('/alertas')} />
            <BotaoGrande icon="map" texto="Ver o mapa" onPress={onVerMapa} />
            <BotaoGrande icon="campaign" texto="Contar o que está acontecendo" onPress={() => router.push('/relatos')} />
            <BotaoGrande icon="refresh" texto="Buscar de novo" onPress={atualizar} />
          </View>
        ) : null}
      </View>

      <TelaCheia aberta={verAbrigo} onFechar={() => setVerAbrigo(false)}>
        {proximo ? <Abrigo a={proximo} /> : (
          <View className="gap-gutter-lg">
            <Icon name="home-work" className="text-display-lg text-light-primary" />
            <ThemedText variant="headline" accessibilityRole="header">
              {abrigos.tipo === 'carregando' ? 'Procurando abrigos' : abrigos.tipo === 'erro' ? 'Não foi possível buscar os abrigos' : 'Nenhum abrigo aberto agora'}
            </ThemedText>
            <ThemedText>Se precisar sair de casa, ligue 199 e pergunte para onde ir.</ThemedText>
            <BotaoGrande icon="call" cor="forte" texto="Ligar 199 (Defesa Civil)" rotulo="Ligar para a Defesa Civil, 1 9 9" onPress={() => void Linking.openURL('tel:199').catch(() => {})} />
            {abrigos.tipo === 'erro' ? <BotaoGrande icon="refresh" texto="Tentar de novo" onPress={buscarAbrigos} /> : null}
          </View>
        )}
      </TelaCheia>
    </ScrollView>
  );
}

function Abrigo({ a }: { a: AbrigoNaLista }) {
  const distancia = textoDistancia(a.distanciaKm);
  const vagas = a.vagas > 0 ? `Tem ${a.vagas} ${a.vagas === 1 ? 'lugar' : 'lugares'}.` : 'Está lotado. Ligue 199 antes de ir.';
  const detalhes = `${a.endereco}. ${vagas} ${distancia ? `Fica a ${distancia}.` : ''}`;
  return (
    <View className="gap-gutter-lg">
      <Icon name="home-work" className="text-display-lg text-light-primary" />
      {a.ficticio ? <DemoBadge /> : null}
      <ThemedText variant="headline" accessibilityRole="header">{a.nome}</ThemedText>
      <ThemedText>{a.endereco}</ThemedText>
      <ThemedText variant="titleSmall">{vagas}</ThemedText>
      <ThemedText>{distancia ? `Fica a ${distancia}.` : 'Sem a sua localização, não sabemos a distância.'}</ThemedText>
      <ThemedText>{a.acessivel ? 'Tem acesso para cadeira de rodas.' : 'Não tem acesso para cadeira de rodas.'} {a.aceita_animais ? 'Aceita animais.' : 'Não aceita animais.'}</ThemedText>
      <ThemedText>Informação atualizada {haQuanto(new Date(a.atualizado_em))}.</ThemedText>
      {a.lat !== null && a.lon !== null ? (
        <BotaoGrande icon="directions" cor="forte" texto="Como chegar" dica="Abre o aplicativo de mapas" onPress={() => void Linking.openURL(`https://www.google.com/maps/dir/?api=1&destination=${a.lat},${a.lon}`).catch(() => {})} />
      ) : null}
      <Ouvir texto={`Abrigo mais próximo: ${a.nome}. ${detalhes}`} />
    </View>
  );
}
