import AsyncStorage from '@react-native-async-storage/async-storage';
import { useSyncExternalStore } from 'react';
import { AccessibilityInfo, AppState, PixelRatio, Platform } from 'react-native';

import { CHAVE_MODO, lerEscolha, modoAtivo, type Escolha, type Sistema } from '@/lib/acessivel';

type Estado = {
  ativo: boolean;
  /** Ninguém escolheu ainda neste aparelho: mostra a oferta. */
  oferecer: boolean;
  /** Ligou por causa da fonte, do negrito ou do leitor de tela do sistema. */
  sozinho: boolean;
  menosMovimento: boolean;
};

// Um estado só para o app inteiro.
let escolha: Escolha = null;
let lida = false;
let sistema: Sistema = { escalaFonte: PixelRatio.getFontScale(), negrito: false, leitorDeTela: false };
let menosMovimento = false;
let estado: Estado = { ativo: false, oferecer: false, sozinho: false, menosMovimento: false };
const ouvintes = new Set<() => void>();

function publicar() {
  const ativo = modoAtivo(escolha, sistema);
  estado = { ativo, oferecer: lida && escolha === null, sozinho: ativo && escolha === null, menosMovimento };
  ouvintes.forEach((f) => f());
}

async function conferirSistema() {
  const sim = (p: Promise<boolean>) => p.catch(() => false);
  const [negrito, leitor, parado] = await Promise.all([
    Platform.OS === 'ios' ? sim(AccessibilityInfo.isBoldTextEnabled()) : false,
    // Na web o navegador não informa o leitor de tela, e o react-native-web responde sempre "sim".
    Platform.OS === 'web' ? false : sim(AccessibilityInfo.isScreenReaderEnabled()),
    sim(AccessibilityInfo.isReduceMotionEnabled()),
  ]);
  sistema = { escalaFonte: PixelRatio.getFontScale(), negrito, leitorDeTela: leitor };
  menosMovimento = parado;
  publicar();
}

let iniciado = false;
function iniciar() {
  if (iniciado) return;
  iniciado = true;
  AsyncStorage.getItem(CHAVE_MODO)
    .catch(() => null)
    .then((texto) => {
      if (escolha === null) escolha = lerEscolha(texto); // quem tocou antes da leitura terminar manda
      lida = true;
      publicar();
    });
  void conferirSistema();
  // A pessoa pode mudar os ajustes do celular e voltar.
  AppState.addEventListener('change', (s) => {
    if (s === 'active') void conferirSistema();
  });
  if (Platform.OS !== 'web') AccessibilityInfo.addEventListener('screenReaderChanged', () => void conferirSistema());
  AccessibilityInfo.addEventListener('reduceMotionChanged', () => void conferirSistema());
}

const assinar = (f: () => void) => {
  iniciar();
  ouvintes.add(f);
  return () => void ouvintes.delete(f);
};
const atual = () => estado;

/** Liga ou desliga e guarda no aparelho. */
export function escolherModo(ligado: boolean) {
  escolha = ligado ? 'ligado' : 'desligado';
  lida = true;
  publicar();
  AsyncStorage.setItem(CHAVE_MODO, escolha).catch(() => {});
}

export const useModoAcessivel = () => useSyncExternalStore(assinar, atual, atual);
