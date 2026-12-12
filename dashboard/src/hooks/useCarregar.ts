import { useCallback, useEffect, useState } from 'react';

import { ErroApi } from '../services/api';

export type Carregamento<T> = {
  dados: T | null;
  erro: ErroApi | null;
  carregando: boolean;
  recarregar: () => void;
};

type Estado<T> = { chave: string | null; dados: T | null; erro: ErroApi | null };

/**
 * Chama `carregar` quando as dependências (valores simples) mudam. Enquanto carrega, mantém os
 * dados anteriores; `carregando` é verdadeiro até a resposta da chamada atual chegar.
 */
export function useCarregar<T>(carregar: () => Promise<T>, deps: (string | number | boolean | null)[]): Carregamento<T> {
  const [versao, setVersao] = useState(0);
  const chave = JSON.stringify([...deps, versao]);
  const [estado, setEstado] = useState<Estado<T>>({ chave: null, dados: null, erro: null });

  useEffect(() => {
    let ativo = true;
    carregar()
      .then((dados) => {
        if (ativo) setEstado({ chave, dados, erro: null });
      })
      .catch((e: unknown) => {
        if (ativo) setEstado({ chave, dados: null, erro: e instanceof ErroApi ? e : new ErroApi(0, String(e)) });
      });
    return () => {
      ativo = false;
    };
    // `carregar` muda a cada render; o que importa são as dependências (na chave).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chave]);

  const recarregar = useCallback(() => setVersao((v) => v + 1), []);
  return { dados: estado.dados, erro: estado.erro, carregando: estado.chave !== chave, recarregar };
}
