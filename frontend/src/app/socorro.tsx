import { useRef, useState } from 'react';
import { Pressable } from 'react-native';

import { AvisoDemonstracao } from '@/components/pedidos/aviso-demonstracao';
import { ListaPedidos } from '@/components/pedidos/lista-pedidos';
import { Screen } from '@/components/screen';
import { ThemedText } from '@/components/themed-text';
import { useLocalizacao } from '@/hooks/use-localizacao';
import { usePedidos } from '@/hooks/use-pedidos';
import { SOS } from '@/lib/pedidos';

const ESPERA_POSICAO_MS = 4000;

export default function SocorroScreen() {
  const { pedidos, criar, tentarAgora } = usePedidos();
  const { permissao, posicao, atualizar } = useLocalizacao();
  const [enviando, setEnviando] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);
  const ocupado = useRef(false); // dois toques seguidos não criam dois pedidos

  const pedir = async () => {
    if (ocupado.current) return;
    ocupado.current = true;
    setEnviando(true);
    setAviso(null);
    try {
      // Espera pouco pela posição atual; se ela não vier, vale a última conhecida, ou nenhuma.
      const limite = new Promise<null>((fim) => setTimeout(() => fim(null), ESPERA_POSICAO_MS));
      const atual = permissao === 'concedida' ? ((await Promise.race([atualizar(), limite])) ?? posicao) : null;
      const guardado = await criar({ tipo: 'socorro', ...(atual ? { lat: atual.latitude, lon: atual.longitude } : {}) });
      const semPosicao = atual ? '' : 'O pedido foi feito sem a sua localização. ';
      setAviso(`${semPosicao}${guardado ? '' : 'O aparelho não conseguiu guardar o pedido: não feche o app até ele ser enviado.'}` || null);
    } finally {
      ocupado.current = false;
      setEnviando(false);
    }
  };

  return (
    <Screen title="Socorro" subtitle="Registra um pedido de socorro com a sua localização, se você permitir.">
      <AvisoDemonstracao />

      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Registrar pedido de socorro de demonstração"
        accessibilityHint="Não avisa a Defesa Civil nem os Bombeiros"
        accessibilityState={{ busy: enviando, disabled: enviando }}
        disabled={enviando}
        onPress={pedir}
        className="my-gutter-lg h-56 w-56 items-center justify-center self-center rounded-full border-2 border-light-outline bg-risk-evacuate active:scale-95 active:opacity-80">
        <ThemedText variant="headline" tone="none" className="text-center text-on-risk-evacuate">
          {enviando ? 'REGISTRANDO' : 'PEDIR SOCORRO'}
        </ThemedText>
        <ThemedText variant="titleSmall" tone="none" className="text-center text-on-risk-evacuate">
          demonstração
        </ThemedText>
      </Pressable>

      {permissao === 'negada' ? (
        <ThemedText tone="muted">Sem permissão de localização, o pedido vai sem o lugar onde você está.</ThemedText>
      ) : null}
      {aviso ? <ThemedText accessibilityLiveRegion="assertive">{aviso}</ThemedText> : null}

      <ListaPedidos pedidos={pedidos.filter((p) => SOS.includes(p.envio.tipo))} onTentar={tentarAgora} />
    </Screen>
  );
}
