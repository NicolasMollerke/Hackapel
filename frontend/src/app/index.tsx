import { useRef, useState } from 'react';
import { View } from 'react-native';

import { BotaoGrande } from '@/components/acessivel/botao-grande';
import { InicioAcessivel } from '@/components/acessivel/inicio';
import { InterruptorAcessivel } from '@/components/acessivel/interruptor';
import { LayersMenu } from '@/components/mapa/layers-menu';
import { LocateButton } from '@/components/mapa/locate-button';
import { MapCanvas } from '@/components/mapa/map-canvas';
import { MapLegend } from '@/components/mapa/map-legend';
import { RiskBanner } from '@/components/mapa/risk-banner';
import { ShelterSheet } from '@/components/mapa/shelter-sheet';
import type { MapCanvasHandle } from '@/components/mapa/types';
import { ZoneDetailCard } from '@/components/mapa/zone-detail-card';
import { OfflineBanner } from '@/components/offline-banner';
import { LoadingCard, MessageCard } from '@/components/status-card';
import { StatusHeader } from '@/components/status-header';
import { useLocalizacao } from '@/hooks/use-localizacao';
import { useModoAcessivel } from '@/hooks/use-modo-acessivel';
import { usePrevisaoMapa } from '@/hooks/use-previsao-mapa';
import { diaEHora } from '@/lib/formato';
import { TEXTO_FALHA, TEXTO_SEM_PUBLICACAO, type Falha } from '@/lib/mapa-publico';
import type { Acao } from '@/services/api';

const MOTIVO_OFFLINE: Record<Falha, string> = {
  'sem-conexao': 'Offline',
  servidor: 'Servidor com erro',
  geometria: 'Mapa novo incompleto',
};

/** Aba inicial: o mapa ou, no modo acessível, a situação em letras grandes (com o mapa em "Ver mais"). */
export default function InicioScreen() {
  const { ativo } = useModoAcessivel();
  const [verMapa, setVerMapa] = useState(false);
  if (ativo && !verMapa) return <InicioAcessivel onVerMapa={() => setVerMapa(true)} />;
  return <MapaScreen onVoltar={ativo ? () => setVerMapa(false) : null} />;
}

function MapaScreen({ onVoltar }: { onVoltar: (() => void) | null }) {
  const { estado, recarregar } = usePrevisaoMapa();
  const { permissao, posicao, atualizar } = useLocalizacao();
  const mapa = useRef<MapCanvasHandle>(null);

  const [camadasAbertas, setCamadasAbertas] = useState(false);
  const [mostrarPrevisao, setMostrarPrevisao] = useState(true);
  const [areaSelecionada, setAreaSelecionada] = useState<Acao | null>(null);

  const localizar = async () => {
    const atual = (await atualizar()) ?? posicao;
    if (atual) mapa.current?.centralizar(atual);
  };

  const pronto = estado.tipo === 'pronto' ? estado : null;
  const areas = pronto?.areas.features ?? [];
  // O servidor responder com erro não é falta de conexão.
  const falha = estado.tipo === 'erro' ? estado.causa : (pronto?.offline ?? null);
  const online = estado.tipo === 'carregando' ? null : falha !== 'sem-conexao';
  const atualizadoEm = estado.tipo === 'pronto' || estado.tipo === 'sem-publicacao' ? estado.atualizadoEm : null;

  return (
    <View className="flex-1 bg-light-surface">
      <StatusHeader
        online={online}
        atualizadoEm={atualizadoEm}
        dadosDe={pronto?.publicacao.emitida_em ? `Previsão emitida ${diaEHora(new Date(pronto.publicacao.emitida_em))}` : null}
      />

      {onVoltar ? (
        <View className="bg-light-surface-container-lowest p-gutter-md"><BotaoGrande icon="arrow-back" texto="Voltar" onPress={onVoltar} /></View>
      ) : (
        <InterruptorAcessivel />
      )}

      {pronto?.offline ? (
        <OfflineBanner
          motivo={MOTIVO_OFFLINE[pronto.offline]}
          descricao="mapa salvo" salvoEm={pronto.atualizadoEm} onAtualizar={recarregar} />
      ) : null}

      <View className="relative flex-1 overflow-hidden">
        <MapCanvas
          ref={mapa}
          areas={areas}
          mostrarPrevisao={mostrarPrevisao}
          mostrarUsuario={permissao === 'concedida'}
          onSelecionarArea={(acao) => {
            setCamadasAbertas(false);
            setAreaSelecionada(acao);
          }}
        />

        <View className="absolute left-gutter-md right-gutter-md top-gutter-md z-10">
          {estado.tipo === 'pronto' ? (
            <RiskBanner
              publicacao={estado.publicacao}
              areas={areas}
              permissao={permissao}
              posicao={posicao}
            />
          ) : estado.tipo === 'carregando' ? (
            <LoadingCard texto="Carregando o mapa publicado..." />
          ) : estado.tipo === 'erro' ? (
            <MessageCard
              icon={estado.causa === 'sem-conexao' ? 'wifi-off' : 'error-outline'}
              titulo={TEXTO_FALHA[estado.causa].titulo}
              texto={TEXTO_FALHA[estado.causa].texto}
              onTentarDeNovo={recarregar}
            />
          ) : (
            <MessageCard
              icon="event-busy"
              titulo="Nenhum mapa publicado agora"
              texto={TEXTO_SEM_PUBLICACAO[estado.motivo]}
              onTentarDeNovo={recarregar}
            />
          )}
        </View>

        {pronto && mostrarPrevisao ? (
          <View className="absolute bottom-gutter-md left-gutter-md z-10">
            <MapLegend />
          </View>
        ) : null}

        <View className="absolute bottom-gutter-md right-gutter-md z-20 items-end gap-gutter-sm">
          <LayersMenu
            aberto={camadasAbertas}
            onAlternar={() => setCamadasAbertas((aberto) => !aberto)}
            mostrarPrevisao={mostrarPrevisao}
            onAlternarPrevisao={() => setMostrarPrevisao((visivel) => !visivel)}
          />
          <LocateButton onPress={localizar} disabled={permissao !== 'concedida'} />
        </View>

        {areaSelecionada ? (
          <View className="absolute bottom-gutter-md left-gutter-md right-gutter-md z-30">
            <ZoneDetailCard acao={areaSelecionada} onFechar={() => setAreaSelecionada(null)} />
          </View>
        ) : null}
      </View>

      <ShelterSheet posicao={permissao === 'concedida' ? posicao : null} />
    </View>
  );
}
