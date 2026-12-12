import { diaDe, fmtHora, hojeIso } from '../lib/formato';
import type { PainelResumo } from '../services/api';

type Props = { execucao: PainelResumo['execucao'] | null };

function textoExecucao(execucao: PainelResumo['execucao']): string {
  const quando = diaDe(execucao.iniciada_em) === hojeIso() ? 'hoje às' : 'em';
  return `Modelo rodou ${quando} ${fmtHora(execucao.iniciada_em)} · ${execucao.status}`;
}

export function TopBar({ execucao }: Props) {
  return (
    <header className="sticky top-0 z-20 bg-light-surface-container-lowest border-b border-light-outline-variant px-gutter-xl py-gutter-md flex items-center justify-between gap-gutter-lg">
      <div className="flex items-center gap-gutter-lg">
        <span className="font-headline text-title-lg text-light-primary">Defesa Civil de Pelotas · Painel MARÉ</span>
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
        <span className="font-headline text-label-md text-light-on-surface">Agente da Defesa Civil</span>
      </div>
    </header>
  );
}
