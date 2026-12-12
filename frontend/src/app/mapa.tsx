import { useFocusEffect } from 'expo-router';
import { setStatusBarStyle } from 'expo-status-bar';
import { useCallback, useRef, useState } from 'react';
import { Pressable, View } from 'react-native';

import { Icon } from '@/components/icon';
import { LayersMenu } from '@/components/mapa/layers-menu';
import { LocateButton } from '@/components/mapa/locate-button';
import { MapCanvas } from '@/components/mapa/map-canvas';
import { MapLegend } from '@/components/mapa/map-legend';
import { MapStatus } from '@/components/mapa/map-status';
import { RiskBanner } from '@/components/mapa/risk-banner';
import { ShelterSheet } from '@/components/mapa/shelter-sheet';
import { StatusHeader } from '@/components/mapa/status-header';
import type { MapCanvasHandle } from '@/components/mapa/types';
import { ZoneDetailCard } from '@/components/mapa/zone-detail-card';
import { ThemedText } from '@/components/themed-text';
import { useLocalizacao } from '@/hooks/use-localizacao';
import { usePrevisaoMapa } from '@/hooks/use-previsao-mapa';
import { horaMinuto } from '@/lib/formato';
import type { Acao } from '@/services/api';

export default function MapaScreen() {
  const { estado, recarregar } = usePrevisaoMapa();
  const { permissao, posicao, atualizar } = useLocalizacao();
  const mapa = useRef<MapCanvasHandle>(null);

  const [camadasAbertas, setCamadasAbertas] = useState(false);
  const [mostrarPrevisao, setMostrarPrevisao] = useState(true);
  const [areaSelecionada, setAreaSelecionada] = useState<Acao | null>(null);

  // O cabeçalho é escuro: texto claro na barra de status só enquanto esta aba está aberta.
  useFocusEffect(
    useCallback(() => {
      setStatusBarStyle('light');
      return () => setStatusBarStyle('dark');
    }, []),
  );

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
        <View className="flex-row items-center justify-between gap-gutter-sm bg-light-inverse-surface px-gutter-lg py-gutter-xs">
          <View className="flex-1 flex-row items-center gap-gutter-xs">
            <Icon name="cloud-off" className="text-title-lg text-light-inverse-on-surface" />
            <ThemedText variant="label" tone="none" className="text-light-inverse-on-surface">
              Offline – mapa salvo às {horaMinuto(pronto.atualizadoEm)}
            </ThemedText>
          </View>
          <Pressable
            onPress={recarregar}
            accessibilityRole="button"
            accessibilityLabel="Tentar atualizar o mapa"
            className="min-h-12 justify-center rounded px-gutter-sm active:bg-light-secondary">
            <ThemedText variant="label" tone="none" className="text-light-inverse-primary">
              Atualizar
            </ThemedText>
          </Pressable>
        </View>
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
            <MapStatus tipo="carregando" />
          ) : (
            <MapStatus tipo={estado.tipo} onTentarDeNovo={recarregar} />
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
