import { useAcao } from '../hooks/useAcao';
import { useAgora } from '../hooks/useAgora';
import type { EstadoNovidades } from '../hooks/useNovidades';
import { BOTAO } from '../lib/estilos';
import { minutos, porQueNaoTreinar, tempoDoTreino } from '../lib/treino';
import { cancelarTreino, pedirTarefa, type Tarefa } from '../services/aprendizado';
import type { Capacidade } from '../services/central';
import { CLASSE_CARTAO } from './Cartao';
import { Recado } from './ui';

type Props = { treino: Capacidade; estimativa_s?: number; tarefa: Tarefa | null; novidades: EstadoNovidades };

/** Treina um candidato em segundo plano. O modelo ativo só muda em "Promover", mais abaixo. */
export function TreinoCandidato({ treino, estimativa_s, tarefa, novidades }: Props) {
  const { ocupado, erro, executar } = useAcao(novidades.conferir);
  const atual = novidades.dados?.tarefa ?? tarefa;
  const t = atual?.tipo === 'candidato' ? atual : null;
  const rodando = t?.situacao === 'em_andamento';
  const motivo = porQueNaoTreinar(treino, atual);
  return (
    <section aria-labelledby="t-treino" className={`${CLASSE_CARTAO} flex flex-col gap-gutter-sm`}>
      <h2 id="t-treino" className="font-headline text-title-lg">Treinar um candidato</h2>
      <p className="font-body text-body-md text-light-on-surface-variant max-w-3xl">
        Aprende com as medições de 2024 a 2026, refaz as previsões das duas cheias e compara com o modelo ativo. Roda em segundo plano neste computador. O modelo ativo não muda: promover é outra decisão, sua.
      </p>
      {rodando ? <Etapas t={t} estimativa_s={estimativa_s} /> : (
        <div className="flex flex-wrap items-center gap-gutter-md">
          <button type="button" disabled={ocupado || !!motivo} aria-describedby="motivo-treino" className={BOTAO.primario} onClick={() => void executar(() => pedirTarefa('candidato'), 'Começou')}>Treinar modelo candidato</button>
          <span id="motivo-treino" className="font-body text-body-md">{motivo ?? (estimativa_s ? `Leva cerca de ${minutos(estimativa_s)}.` : '')}</span>
        </div>
      )}
      {t && !rodando && t.mensagem && (
        <Recado tom={t.situacao === 'concluida' ? (t.mensagem.startsWith('Pode promover') ? 'ok' : 'atencao') : t.situacao === 'cancelada' ? 'info' : 'erro'}>
          {t.situacao === 'falhou' && 'O último treino não terminou. '}{t.mensagem}
        </Recado>
      )}
      {erro && <Recado tom="erro">{erro}</Recado>}
    </section>
  );
}

function Etapas({ t, estimativa_s }: { t: Tarefa; estimativa_s?: number }) {
  const agora = useAgora(5000);
  const { ocupado, erro, feito, executar } = useAcao();
  return (
    <div className="flex flex-col gap-gutter-sm">
      <p className="font-body text-body-md" role="status"><strong>Etapa {t.passo} de {t.passos}:</strong> {t.descricao}.</p>
      <progress value={t.passo - 0.5} max={t.passos} aria-label="Andamento do treino" className="w-full max-w-xl h-3 accent-light-primary" />
      <p className="font-body text-body-md text-light-on-surface-variant">{tempoDoTreino(t, estimativa_s, agora.getTime())} Você pode continuar usando a central.</p>
      <div><button type="button" disabled={ocupado || !!feito} className={BOTAO.secundario} onClick={() => void executar(() => cancelarTreino(t.id), 'Cancelando')}>{feito ? 'Cancelando…' : 'Cancelar treino'}</button></div>
      {erro && <Recado tom="erro">{erro}</Recado>}
    </div>
  );
}
