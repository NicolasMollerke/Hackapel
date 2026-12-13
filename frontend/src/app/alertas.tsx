import { RefreshControl, ScrollView, View } from 'react-native';

import { AlertaCard } from '@/components/avisos/alerta-card';
import { OrientacoesCard } from '@/components/avisos/orientacoes-card';
import { SituacaoCard } from '@/components/avisos/situacao-card';
import { OfflineBanner } from '@/components/offline-banner';
import { LoadingCard, MessageCard } from '@/components/status-card';
import { StatusHeader } from '@/components/status-header';
import { ThemedText } from '@/components/themed-text';
import { colors } from '@/constants/design-tokens';
import { useAvisos } from '@/hooks/use-avisos';
import { useLocalizacao } from '@/hooks/use-localizacao';

/** Tela Avisos (aba Alertas): situação da região do usuário e alertas oficiais em vigor. */
export default function AvisosScreen() {
  const { permissao, posicao } = useLocalizacao();
  const { estado, recarregar, atualizar, atualizando } = useAvisos(posicao);
  const pronto = estado.tipo === 'pronto' ? estado : null;
  const online = estado.tipo === 'carregando' ? null : estado.tipo === 'erro' ? !estado.semConexao : !pronto?.semConexao;

  // Orientações: do alerta que vale para a região do usuário; senão, do mais grave.
  const alertaDaRegiao = pronto?.alertas.find((a) => a.id === pronto.situacao.alerta_id);
  const alertaOrientacoes = alertaDaRegiao ?? pronto?.alertas.find((a) => a.orientacoes.length > 0);

  return (
    <View className="flex-1 bg-light-surface">
      <StatusHeader online={online} atualizadoEm={pronto?.atualizadoEm ?? null} />
      {pronto?.offline ? (
        <OfflineBanner
          motivo={pronto.semConexao ? 'Offline' : 'Servidor com erro'}
          descricao="avisos salvos" salvoEm={pronto.atualizadoEm} onAtualizar={atualizar} />
      ) : null}

      <ScrollView
        className="flex-1"
        contentContainerClassName="gap-gutter-lg px-page-margin pb-section pt-gutter-lg"
        refreshControl={
          // RefreshControl não aceita className: cores dos tokens em JS.
          <RefreshControl
            refreshing={atualizando}
            onRefresh={atualizar}
            colors={[colors['light-primary']]}
            tintColor={colors['light-primary']}
          />
        }>
        <ThemedText variant="headline" accessibilityRole="header">
          Alertas oficiais
        </ThemedText>

        {estado.tipo === 'carregando' ? <LoadingCard texto="Carregando os avisos..." /> : null}

        {estado.tipo === 'erro' ? (
          <MessageCard
            icon={estado.semConexao ? 'wifi-off' : 'error-outline'}
            titulo={estado.semConexao ? 'Sem conexão' : 'O servidor respondeu com erro'}
            texto="Não foi possível baixar os avisos e não há avisos salvos neste aparelho. Isto não quer dizer que não há risco."
            onTentarDeNovo={recarregar}
          />
        ) : null}

        {pronto ? (
          <>
            <SituacaoCard
              situacao={pronto.situacao}
              permissao={permissao}
              temPosicao={posicao !== null}
              demonstracao={alertaDaRegiao?.origem === 'demonstracao'}
            />

            <View className="gap-gutter-md" accessibilityLabel="Áreas sob aviso em Pelotas">
              <ThemedText variant="title" accessibilityRole="header">
                Áreas sob aviso em Pelotas
              </ThemedText>
              {pronto.alertas.length === 0 ? (
                <MessageCard
                  icon="notifications-off"
                  titulo="Nenhum aviso em vigor"
                  texto="Quando a Defesa Civil publicar um aviso para Pelotas, ele aparece aqui."
                />
              ) : (
                pronto.alertas.map((alerta) => <AlertaCard key={alerta.id} alerta={alerta} />)
              )}
            </View>

            {alertaOrientacoes && alertaOrientacoes.orientacoes.length > 0 ? (
              <OrientacoesCard
                orientacoes={alertaOrientacoes.orientacoes}
                origem={alertaOrientacoes.titulo}
              />
            ) : null}
          </>
        ) : null}
      </ScrollView>
    </View>
  );
}
