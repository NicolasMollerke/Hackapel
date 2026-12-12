import { useRef, useState } from 'react';
import { View } from 'react-native';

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
import { useBarraStatusClara } from '@/hooks/use-barra-status-clara';
import { useLocalizacao } from '@/hooks/use-localizacao';
import { usePrevisaoMapa } from '@/hooks/use-previsao-mapa';
import type { Acao } from '@/services/api';

export default function MapaScreen() {
  const { estado, recarregar } = usePrevisaoMapa();
  const { permissao, posicao, atualizar } = useLocalizacao();
  const mapa = useRef<MapCanvasHandle>(null);

  const [camadasAbertas, setCamadasAbertas] = useState(false);
  const [mostrarPrevisao, setMostrarPrevisao] = useState(true);
  const [areaSelecionada, setAreaSelecionada] = useState<Acao | null>(null);

  useBarraStatusClara();

  const localizar = async () => {
    const atual = (await atualizar()) ?? posicao;
    if (atual) mapa.current?.centralizar(atual);
  };

  const pronto = estado.tipo === 'pronto' ? estado : null;
  const areas = pronto?.areas.features ?? [];
  const online =
    estado.tipo === 'carregando' ? null : estado.tipo === 'erro' ? false : !pronto?.offline;
  const atualizadoEm = estado.tipo === 'pronto' || estado.tipo === 'sem-previsao' ? estado.atualizadoEm : null;

  return (
    <View className="flex-1 bg-light-surface">
      <StatusHeader online={online} atualizadoEm={atualizadoEm} />

      {pronto?.offline ? (
        <OfflineBanner descricao="mapa salvo" salvoEm={pronto.atualizadoEm} onAtualizar={recarregar} />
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
              previsao={estado.previsao}
              areas={areas}
              validada={estado.validada}
              permissao={permissao}
              posicao={posicao}
            />
          ) : estado.tipo === 'carregando' ? (
            <LoadingCard texto="Carregando a previsão..." />
          ) : estado.tipo === 'erro' ? (
            <MessageCard
              icon="wifi-off"
              titulo="Sem conexão com o servidor"
              texto="Não foi possível baixar a previsão e não há mapa salvo neste aparelho."
              onTentarDeNovo={recarregar}
            />
          ) : (
            <MessageCard
              icon="event-busy"
              titulo="Nenhuma previsão publicada"
              texto="Quando a Defesa Civil publicar uma previsão, as áreas de risco aparecem aqui."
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

      <ShelterSheet />
    </View>
  );
}
