import { diaDe, fmtHora, hojeIso } from '../lib/formato';
import { BOTAO } from '../lib/estilos';
import { NOME_PERFIL, useAgente } from '../lib/sessao';
import type { PainelResumo } from '../services/api';

type Props = { execucao: PainelResumo['execucao'] | null; menuAberto: boolean; onMenu: () => void; onSair: () => void };

function textoExecucao(execucao: PainelResumo['execucao']): string {
  const quando = diaDe(execucao.iniciada_em) === hojeIso() ? 'hoje às' : 'em';
  if (execucao.status === 'erro') {
    return `A última tentativa falhou ${quando} ${fmtHora(execucao.iniciada_em)}; os números são da rodada anterior`;
  }
  return `Modelo rodou ${quando} ${fmtHora(execucao.iniciada_em)} · ${execucao.status}`;
}

export function TopBar({ execucao, menuAberto, onMenu, onSair }: Props) {
  const agente = useAgente();
  return (
    <header className="sticky top-0 z-20 bg-light-surface-container-lowest border-b border-light-outline-variant px-gutter-lg lg:px-gutter-xl py-gutter-md flex flex-wrap items-center justify-between gap-gutter-md">
      <div className="flex flex-wrap items-center gap-gutter-md lg:gap-gutter-lg">
        <button
          type="button"
          onClick={onMenu}
          aria-label="Abrir menu"
          aria-expanded={menuAberto}
          aria-controls="menu-principal"
          className="lg:hidden min-h-11 min-w-11 rounded border border-light-outline-variant inline-flex items-center justify-center text-light-primary"
        >
          <span className="material-symbols-outlined text-headline-lg" aria-hidden="true">menu</span>
        </button>
        <span className="font-headline text-title-lg text-light-primary">Central da Defesa Civil</span>
        {execucao && (
          <span
            role="status"
            title={execucao.mensagem ?? undefined}
            className="inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-xs rounded-full bg-light-surface-container-low border border-light-outline-variant text-light-on-surface"
          >
            <span
              className={`w-2.5 h-2.5 rounded-full shrink-0 ${execucao.status === 'sucesso' ? 'bg-risk-normal' : 'bg-risk-evacuate'}`}
              aria-hidden="true"
            />
            <span className="font-mono text-mono-md text-light-on-surface tabular-nums">{textoExecucao(execucao)}</span>
          </span>
        )}
      </div>

      <div className="flex items-center gap-gutter-sm shrink-0">
        <span className="material-symbols-outlined text-title-lg text-light-primary" aria-hidden="true">
          account_circle
        </span>
        <span className="font-headline text-label-md text-light-on-surface">
          {agente.nome} · {NOME_PERFIL[agente.perfil]}
        </span>
        <button type="button" onClick={onSair} className={BOTAO.secundario}>Sair</button>
      </div>
    </header>
  );
}
