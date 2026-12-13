import * as Speech from 'expo-speech';
import { useEffect, useState } from 'react';

import { BotaoGrande } from '@/components/acessivel/botao-grande';

/** Lê o texto em voz alta, em português. Sair da tela para a leitura. */
export function Ouvir({ texto }: { texto: string }) {
  const [falando, setFalando] = useState(false);
  useEffect(() => () => void Speech.stop(), []);

  const tocar = () => {
    void Speech.stop();
    if (falando) return setFalando(false);
    const fim = () => setFalando(false);
    setFalando(true);
    Speech.speak(texto, { language: 'pt-BR', rate: 0.9, onDone: fim, onStopped: fim, onError: fim });
  };
  return <BotaoGrande icon={falando ? 'stop' : 'volume-up'} texto={falando ? 'Parar' : 'Ouvir'} rotulo={falando ? 'Parar de ler' : 'Ouvir a situação e o que fazer'} onPress={tocar} />;
}
