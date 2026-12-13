import { useCallback, useEffect, useRef, useState } from 'react';

import { getNovidades, type Novidades } from '../services/aprendizado';

const ouvintes = new Set<() => void>();

/** Recarrega quando a central muda ou a conexão volta. A pergunta ao servidor é uma só, em useNovidades. */
export function useAtualizar(recarregar: () => void) {
  useEffect(() => {
    ouvintes.add(recarregar);
    return () => void ouvintes.delete(recarregar);
  }, [recarregar]);
}

export type EstadoNovidades = {
  dados: Novidades | null;
  /** Desde quando o servidor não responde. */
  semConexaoDesde: Date | null;
  conferir: () => void;
};

const RETORNO_S = 10; // sem conexão, ou com uma tarefa em andamento, pergunta mais vezes
const TAREFA_S = 4;

export function useNovidades(intervaloS: number): EstadoNovidades {
  const [dados, setDados] = useState<Novidades | null>(null);
  const [semConexaoDesde, setSemConexao] = useState<Date | null>(null);
  const anterior = useRef<string | null>(null);
  const caiu = useRef(false);
  const ocupado = useRef(false);

  const conferir = useCallback(async () => {
    if (ocupado.current) return;
    ocupado.current = true;
    try {
      const d = await getNovidades();
      const marca = `${d.execucao_id}/${d.evento_id}`;
      if (caiu.current || (anterior.current !== null && anterior.current !== marca)) ouvintes.forEach((f) => f());
      anterior.current = marca;
      caiu.current = false;
      setDados(d);
      setSemConexao(null);
    } catch {
      caiu.current = true;
      setSemConexao((desde) => desde ?? new Date());
    } finally {
      ocupado.current = false;
    }
  }, []);

  const rodando = dados?.tarefa?.situacao === 'em_andamento';
  const espera = semConexaoDesde ? Math.min(RETORNO_S, intervaloS) : rodando ? TAREFA_S : intervaloS;
  useEffect(() => {
    const agora = () => void conferir();
    const seVisivel = () => document.visibilityState === 'visible' && agora();
    agora();
    const timer = setInterval(seVisivel, espera * 1000);
    window.addEventListener('online', agora);
    document.addEventListener('visibilitychange', seVisivel);
    return () => {
      clearInterval(timer);
      window.removeEventListener('online', agora);
      document.removeEventListener('visibilitychange', seVisivel);
    };
  }, [conferir, espera]);

  return { dados, semConexaoDesde, conferir: () => void conferir() };
}
