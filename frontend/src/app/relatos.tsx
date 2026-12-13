import { useRef, useState } from 'react';
import { Pressable, TextInput, View } from 'react-native';

import { Icon } from '@/components/icon';
import { AvisoDemonstracao } from '@/components/pedidos/aviso-demonstracao';
import { ListaPedidos } from '@/components/pedidos/lista-pedidos';
import { Screen } from '@/components/screen';
import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';
import { NOME_TIPO, TIPOS_RELATO } from '@/constants/tipos-ocorrencia';
import { useLocalizacao } from '@/hooks/use-localizacao';
import { usePedidos } from '@/hooks/use-pedidos';
import type { TipoOcorrencia } from '@/services/api';

const CAMPO =
  'min-h-[56px] rounded border-2 border-light-outline bg-light-surface-container-lowest px-gutter-md py-gutter-sm font-body text-body-md text-light-on-surface';

export default function RelatosScreen() {
  const { pedidos, criar, tentarAgora } = usePedidos();
  const { permissao, posicao } = useLocalizacao();
  const [tipo, setTipo] = useState<TipoOcorrencia | null>(null);
  const [descricao, setDescricao] = useState('');
  const [pessoas, setPessoas] = useState('');
  const [endereco, setEndereco] = useState('');
  const [contato, setContato] = useState('');
  const [comPosicao, setComPosicao] = useState(true);
  const [aviso, setAviso] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const ocupado = useRef(false);

  const enviar = async () => {
    if (ocupado.current) return;
    if (!tipo) return setAviso('Escolha o que está acontecendo.');
    if (!descricao.trim() && tipo === 'relato') return setAviso('Escreva o que está acontecendo.');
    const n = pessoas.trim() ? Number(pessoas) : undefined;
    if (n !== undefined && (!Number.isInteger(n) || n < 1 || n > 500)) return setAviso('Informe o número de pessoas, de 1 a 500.');
    ocupado.current = true;
    setEnviando(true);
    setAviso(null);
    try {
      const guardado = await criar({
        tipo,
        descricao: descricao.trim() || undefined,
        pessoas: n,
        endereco: endereco.trim() || undefined,
        contato: contato.trim() || undefined,
        ...(comPosicao && posicao ? { lat: posicao.latitude, lon: posicao.longitude } : {}),
      });
      setTipo(null);
      setDescricao('');
      setPessoas('');
      setEndereco('');
      setAviso(guardado ? 'Registro guardado. Veja abaixo se já foi enviado.' : 'O aparelho não conseguiu guardar: não feche o app até ele ser enviado.');
    } finally {
      ocupado.current = false;
      setEnviando(false);
    }
  };

  const campo = (rotulo: string, valor: string, mudar: (t: string) => void, extra: object = {}) => (
    <View className="gap-gutter-xs">
      <ThemedText variant="label">{rotulo}</ThemedText>
      <TextInput accessibilityLabel={rotulo} value={valor} onChangeText={mudar} className={CAMPO} {...extra} />
    </View>
  );

  return (
    <Screen title="Relatos" subtitle="Conte o que está acontecendo na sua rua. Sem internet, o relato fica guardado e sai quando a conexão voltar com o app aberto.">
      <AvisoDemonstracao />
      <ThemedView surface="card" className="gap-gutter-lg p-gutter-lg">
        <View accessibilityRole="radiogroup" accessibilityLabel="O que está acontecendo" className="gap-gutter-sm">
          <ThemedText variant="title">O que está acontecendo?</ThemedText>
          {TIPOS_RELATO.map((t) => (
            <Pressable
              key={t}
              onPress={() => setTipo(t)}
              accessibilityRole="radio"
              accessibilityState={{ checked: tipo === t }}
              className={`min-h-[56px] flex-row items-center gap-gutter-md rounded border-2 px-gutter-md ${tipo === t ? 'border-light-primary bg-light-surface-container' : 'border-light-outline-variant'}`}>
              <Icon name={tipo === t ? 'radio-button-checked' : 'radio-button-unchecked'} className="text-title-lg text-light-primary" />
              <ThemedText className="flex-1">{NOME_TIPO[t]}</ThemedText>
            </Pressable>
          ))}
        </View>
        {campo('Descrição', descricao, setDescricao, { multiline: true, maxLength: 2000, textAlignVertical: 'top' })}
        {campo('Quantas pessoas (opcional)', pessoas, setPessoas, { keyboardType: 'number-pad', maxLength: 3 })}
        {campo('Endereço ou ponto de referência (opcional)', endereco, setEndereco, { maxLength: 300 })}
        {campo('Telefone para contato (opcional)', contato, setContato, { keyboardType: 'phone-pad', maxLength: 120 })}
        <Pressable
          onPress={() => setComPosicao((v) => !v)}
          disabled={!posicao}
          accessibilityRole="checkbox"
          accessibilityState={{ checked: comPosicao && !!posicao, disabled: !posicao }}
          className="min-h-[56px] flex-row items-center gap-gutter-md">
          <Icon name={comPosicao && posicao ? 'check-box' : 'check-box-outline-blank'} className="text-headline-md text-light-primary" />
          <ThemedText className="flex-1">
            {posicao ? 'Incluir minha localização' : permissao === 'negada' ? 'Localização sem permissão: informe o endereço' : 'Procurando sua localização'}
          </ThemedText>
        </Pressable>
        {aviso ? <ThemedText accessibilityLiveRegion="polite">{aviso}</ThemedText> : null}
        <Pressable
          onPress={enviar}
          disabled={enviando}
          accessibilityRole="button"
          accessibilityState={{ busy: enviando, disabled: enviando }}
          className="min-h-[56px] items-center justify-center rounded bg-light-primary px-gutter-xl active:bg-light-primary-container">
          <ThemedText variant="title" tone="onPrimary">
            {enviando ? 'Registrando' : 'Enviar para a central de teste'}
          </ThemedText>
        </Pressable>
      </ThemedView>
      <ListaPedidos pedidos={pedidos.filter((p) => p.envio.tipo !== 'socorro')} onTentar={tentarAgora} />
    </Screen>
  );
}
