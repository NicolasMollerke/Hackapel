import { useCallback, useState } from 'react';

import { ErroApi } from '../services/api';

/** Executa uma gravação mostrando ocupado, erro e confirmação. Devolve se deu certo. */
export function useAcao(aoConcluir?: () => void) {
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [feito, setFeito] = useState<string | null>(null);
  const executar = useCallback(
    async (acao: () => Promise<unknown>, mensagem: string): Promise<boolean> => {
      setOcupado(true);
      setErro(null);
      setFeito(null);
      try {
        await acao();
        setFeito(mensagem);
        aoConcluir?.();
        return true;
      } catch (falha) {
        setErro(falha instanceof ErroApi ? falha.message : String(falha));
        return false;
      } finally {
        setOcupado(false);
      }
    },
    [aoConcluir],
  );
  return { ocupado, erro, feito, executar };
}
