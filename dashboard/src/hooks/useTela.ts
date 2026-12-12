import { useEffect, useState } from 'react';

import { TELAS, type Tela } from '../lib/telas';

function telaDoHash(): Tela {
  const hash = window.location.hash.replace('#', '') as Tela;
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
