import { useEffect, useState } from 'react';

import { TELAS, type Tela } from '../lib/telas';

function telaDoHash(): Tela {
  // "#mapa-de-risco?h=24&c=D": depois do "?" vem a seleção (useSelecao).
  const hash = window.location.hash.slice(1).split('?')[0] as Tela;
  return TELAS.includes(hash) ? hash : 'visao-geral';
}

/** Tela atual pelo #hash da URL (os links do menu são âncoras, como no protótipo). */
export function useTela(): Tela {
  const [tela, setTela] = useState<Tela>(telaDoHash);
  useEffect(() => {
    const mudar = () => {
      setTela(telaDoHash());
      window.scrollTo({ top: 0 });
    };
    window.addEventListener('hashchange', mudar);
    return () => window.removeEventListener('hashchange', mudar);
  }, []);
  return tela;
}
