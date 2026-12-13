import { useRef, useState } from 'react';
import { Pressable, View } from 'react-native';

import { DepoisDoSocorro } from '@/components/acessivel/depois-do-socorro';
import { AvisoDemonstracao } from '@/components/pedidos/aviso-demonstracao';
import { ListaPedidos } from '@/components/pedidos/lista-pedidos';
import { Screen } from '@/components/screen';
import { ThemedText } from '@/components/themed-text';
import { useLocalizacao } from '@/hooks/use-localizacao';
import { useModoAcessivel } from '@/hooks/use-modo-acessivel';
import { usePedidos } from '@/hooks/use-pedidos';
import { diaEHora } from '@/lib/formato';
import { confirmados, pedidoAtivo, SOS, TEXTO_ESTADO, TEXTO_FALHA_ENVIO, type Pedido } from '@/lib/pedidos';

const ESPERA_POSICAO_MS = 4000;

export default function SocorroScreen() {
  const { pedidos, socorro, tentarAgora } = usePedidos();
  const { permissao, posicao, atualizar } = useLocalizacao();
  const [enviando, setEnviando] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);
  const { ativo: acessivel, menosMovimento } = useModoAcessivel();
  const [telaCheia, setTelaCheia] = useState(false);
  const ocupado = useRef(false); // dois toques seguidos não leem a posição duas vezes
  const ativo = pedidoAtivo(pedidos);

  const pedir = async () => {
    if (ocupado.current) return;
    ocupado.current = true;
    setEnviando(true);
    setAviso(null);
    try {
      // Espera pouco pela posição atual; se ela não vier, vale a última conhecida, ou nenhuma.
      const limite = new Promise<null>((fim) => setTimeout(() => fim(null), ESPERA_POSICAO_MS));
      const atual = permissao === 'concedida' ? ((await Promise.race([atualizar(), limite])) ?? posicao) : null;
      // Com um pedido aberto, o toque atualiza o mesmo pedido: nunca cria outro na fila da Defesa Civil.
      const { guardado } = await socorro(atual ? { lat: atual.latitude, lon: atual.longitude } : {});
      const semPosicao = atual ? '' : 'O pedido foi feito sem a sua localização. ';
      setAviso(`${semPosicao}${guardado ? '' : 'O aparelho não conseguiu guardar o pedido: não feche o app até ele ser enviado.'}` || null);
      if (acessivel) setTelaCheia(true);
    } finally {
      ocupado.current = false;
      setEnviando(false);
    }
  };

  const rotulo = ativo ? 'Ainda preciso de ajuda' : 'Pedir socorro';
  return (
    <Screen title="Socorro" subtitle="Registra um pedido de socorro com a sua localização, se você permitir.">
      <AvisoDemonstracao />

      {ativo ? <PedidoAtivo p={ativo} /> : null}

      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`${rotulo} (demonstração)`}
        accessibilityHint={
          ativo
            ? 'Atualiza o mesmo pedido com a sua posição e o horário, sem criar outro. Não avisa a Defesa Civil nem os Bombeiros'
            : 'Não avisa a Defesa Civil nem os Bombeiros'
        }
        accessibilityState={{ busy: enviando, disabled: enviando }}
        disabled={enviando}
        onPress={pedir}
        className={`my-gutter-lg items-center justify-center self-center border-2 border-light-outline bg-risk-evacuate px-gutter-md active:opacity-80 ${
          acessivel ? 'min-h-[160px] w-full rounded-lg py-gutter-xl' : 'min-h-[224px] w-[224px] rounded-full'
        } ${menosMovimento ? '' : 'active:scale-95'}`}>
        <ThemedText variant="headline" tone="none" className="text-center text-on-risk-evacuate">
          {enviando ? 'REGISTRANDO' : rotulo.toUpperCase()}
        </ThemedText>
        <ThemedText variant="titleSmall" tone="none" className="text-center text-on-risk-evacuate">
          demonstração
        </ThemedText>
      </Pressable>

      {permissao === 'negada' ? (
        <ThemedText tone="muted">Sem permissão de localização, o pedido vai sem o lugar onde você está.</ThemedText>
      ) : null}
      {aviso ? <ThemedText accessibilityLiveRegion="assertive">{aviso}</ThemedText> : null}

      <ListaPedidos pedidos={pedidos.filter((p) => SOS.includes(p.envio.tipo) && p !== ativo)} onTentar={tentarAgora} />
      <DepoisDoSocorro p={ativo} aviso={aviso} aberta={telaCheia} onFechar={() => setTelaCheia(false)} />
    </Screen>
  );
}

/** O pedido em aberto: situação, número e quantas vezes a pessoa tocou. */
function PedidoAtivo({ p }: { p: Pedido }) {
  const toques = p.envio.toques ?? 1;
  const faltaEnviar = p.estado !== 'pendente' && toques > confirmados(p);
  const { titulo, texto } = TEXTO_ESTADO[p.estado];
  const primeiro = diaEHora(new Date(p.envio.criada_em));
  const ultimo = p.envio.atualizada_em ? diaEHora(new Date(p.envio.atualizada_em)) : null;
  return (
    <View
      accessibilityLiveRegion="polite"
      className="gap-gutter-sm rounded-md border-2 border-light-outline bg-light-surface-container-lowest p-gutter-lg">
      <ThemedText variant="title">Seu pedido de socorro</ThemedText>
      <ThemedText variant="titleSmall">
        {p.estado === 'pendente' ? 'Pendente de envio' : titulo}
        {p.protocolo ? ` · número ${p.protocolo}` : ''}
      </ThemedText>
      <ThemedText>
        {toques === 1 ? `Pedido ${primeiro}.` : `Você tocou ${toques} vezes: a primeira ${primeiro}, a última ${ultimo}.`}
      </ThemedText>
      <ThemedText tone="muted">
        {faltaEnviar ? 'O último toque ainda não foi enviado; o app tenta sozinho. ' : ''}
        {p.falha ? `${TEXTO_FALHA_ENVIO[p.falha]} ` : ''}
        {texto} Tocar de novo atualiza este mesmo pedido.
      </ThemedText>
    </View>
  );
}
