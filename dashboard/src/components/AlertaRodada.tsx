import { useState } from 'react';

import { useAcao } from '../hooks/useAcao';
import { useCarregar } from '../hooks/useCarregar';
import { BOTAO } from '../lib/estilos';
import { fmtDataHora } from '../lib/formato';
import { pode, useAgente } from '../lib/sessao';
import type { PainelResumo } from '../services/api';
import { pedirTarefa } from '../services/aprendizado';
import { getCapacidades } from '../services/central';
import { Recado } from './ui';

const ETAPA: Record<string, string> = {
  ambiente: 'preparar o modelo', aquisicao: 'buscar o nível do canal', meteorologia: 'buscar a previsão do tempo', inferencia: 'calcular a previsão',
  exportacao: 'montar os mapas', importacao: 'gravar no banco',
};

/** A última tentativa falhou: quando, de qual rodada são os números na tela, o motivo e o que fazer. */
export function AlertaRodada({ execucao, rodadaEm, rodando, onPedida }: {
  execucao: PainelResumo['execucao']; rodadaEm: string | null; rodando: boolean; onPedida: () => void;
}) {
  const agente = useAgente();
  const [detalhes, setDetalhes] = useState(false);
  const { dados: capacidades } = useCarregar(getCapacidades, []);
  const { ocupado, erro, executar } = useAcao(onPedida);
  if (execucao.status !== 'erro') return null;
  const podeRodar = !!capacidades?.rodar_modelo.disponivel && pode(agente, 'publicacao');
  return (
    <Recado tom="atencao">
      <div className="flex flex-col gap-gutter-sm">
        <p>
          <strong>A última tentativa de atualizar a previsão falhou</strong>, em {fmtDataHora(execucao.iniciada_em)}.{' '}
          {rodadaEm ? `Os números na tela são da rodada de ${fmtDataHora(rodadaEm)} e continuam valendo até a próxima.` : 'Ainda não há uma rodada com sucesso.'}
        </p>
        {detalhes && (
          <p className="break-words">
            {execucao.etapa_erro ? `Parou ao ${ETAPA[execucao.etapa_erro] ?? execucao.etapa_erro}. ` : ''}
            Mensagem registrada: {execucao.mensagem ?? 'nenhuma'}{' '}
            <a href="#historico" className="underline">Ver todas as rodadas no Histórico</a>
          </p>
        )}
        <div className="flex flex-wrap gap-gutter-sm">
          <button type="button" className={BOTAO.secundario} aria-expanded={detalhes} onClick={() => setDetalhes((v) => !v)}>{detalhes ? 'Esconder detalhes' : 'Ver detalhes'}</button>
          {podeRodar && <button type="button" className={BOTAO.primario} disabled={ocupado || rodando} onClick={() => void executar(() => pedirTarefa('rodada'), 'Começou')}>{rodando ? 'Rodando…' : 'Rodar de novo'}</button>}
        </div>
        {erro && <p role="alert">{erro}</p>}
      </div>
    </Recado>
  );
}
