import { useState } from 'react';

import { useAgora } from '../hooks/useAgora';
import type { EstadoNovidades } from '../hooks/useNovidades';
import { BOTAO } from '../lib/estilos';
import { fmtHora } from '../lib/formato';
import type { Tarefa, TipoTarefa } from '../services/aprendizado';
import { Recado } from './ui';

const NOME: Record<TipoTarefa, string> = { rodada: 'Nova rodada do modelo', aprendizado: 'Registro do aprendizado', candidato: 'Treino do candidato' };

function Andamento({ t }: { t: Tarefa }) {
  const agora = useAgora(1000);
  const s = Math.max(0, Math.round((agora.getTime() - Date.parse(t.iniciada_em)) / 1000));
  const tempo = s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${s % 60} s`;
  return (
    <div className="flex flex-col gap-gutter-xs">
      <span><strong>{NOME[t.tipo]}:</strong> parte {t.passo} de {t.passos}. {t.descricao}, há {tempo}.{t.tentativa > 1 && ` Tentativa ${t.tentativa}.`} Você pode continuar usando a central.</span>
      {t.mensagem && <span className="text-label-md">{t.mensagem}</span>}
    </div>
  );
}

/** Avisos que valem para qualquer tela: sem conexão, execução em andamento, fim da execução e rodada nova. */
export function Faixas({ novidades, rodadaNova, onAbrirRodada }: { novidades: EstadoNovidades; rodadaNova: boolean; onAbrirRodada: () => void }) {
  const { dados, semConexaoDesde, conferir } = novidades;
  const t = dados?.tarefa ?? null;
  // Só fala do fim de uma execução vista em andamento nesta sessão.
  const [acompanhada, setAcompanhada] = useState<number | null>(null);
  if (t?.situacao === 'em_andamento' && acompanhada !== t.id) setAcompanhada(t.id);
  const terminou = t && t.situacao !== 'em_andamento' && t.id === acompanhada;

  return (
    <>
      {semConexaoDesde && (
        <Recado tom="atencao">
          <span className="flex flex-wrap items-center gap-gutter-md">
            Sem conexão com o servidor desde {fmtHora(semConexaoDesde.toISOString())}. Os dados na tela são os últimos recebidos; tudo se atualiza quando a conexão voltar.
            <button type="button" className={BOTAO.secundario} onClick={conferir}>Tentar agora</button>
          </span>
        </Recado>
      )}
      {t?.situacao === 'em_andamento' && <Recado><Andamento t={t} /></Recado>}
      {terminou && (
        <Recado tom={t.situacao === 'concluida' ? (t.mensagem ? 'atencao' : 'ok') : t.situacao === 'cancelada' ? 'info' : 'erro'}>
          <span className="flex flex-wrap items-center gap-gutter-md">
            <span><strong>{NOME[t.tipo]}:</strong> {t.situacao === 'concluida' ? 'terminou.' : t.situacao === 'cancelada' ? '' : 'não terminou.'} {t.mensagem}</span>
            <button type="button" className={BOTAO.secundario} onClick={() => setAcompanhada(null)}>Fechar</button>
          </span>
        </Recado>
      )}
      {rodadaNova && (
        <Recado>
          <span className="flex flex-wrap items-center gap-gutter-md">
            Chegou a rodada das {fmtHora(dados?.execucao_em)}. Esta tela continua na rodada em que você estava, com o que você já preencheu.
            <button type="button" className={BOTAO.primario} onClick={onAbrirRodada}>Abrir a nova rodada</button>
          </span>
        </Recado>
      )}
    </>
  );
}
