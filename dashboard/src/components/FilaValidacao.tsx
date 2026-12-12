import { fmtFaixa, fmtHora, fmtMetros, rotuloHorizonte } from '../lib/formato';
import { CLASSE_STATUS, NOME_CENARIO, NOME_STATUS } from '../lib/risco';
import type { Cenario, HorizonteResumo } from '../services/api';
import { Cartao } from './Cartao';

type Props = {
  horizontes: HorizonteResumo[];
  rodadaEm: string | null;
  onRevisar?: (horizonte: HorizonteResumo) => void;
  className?: string;
};

const CENARIOS: Cenario[] = ['resiste', 'falha'];

/** Um item por horizonte (Hoje, +1, +2, +3): nível central e FAIXA de domicílios nos dois cenários. */
export function FilaValidacao({ horizontes, rodadaEm, onRevisar, className = 'col-span-5' }: Props) {
  return (
    <Cartao className={`${className} flex flex-col justify-between gap-gutter-md`}>
      <header className="flex flex-col gap-gutter-xs">
        <h2 className="font-headline text-title-lg text-light-on-surface">
          Fila de validação{rodadaEm ? ` · Rodada ${fmtHora(rodadaEm)}` : ''}
        </h2>
        <p className="font-body text-body-md text-light-on-surface-variant">
          Um item por horizonte para revisão antes da publicação.
        </p>
      </header>

      <div className="flex flex-col gap-gutter-sm">
        {horizontes.map((h) => {
          const revisadas = CENARIOS.filter((c) => h.previsoes[c] && h.previsoes[c]?.status !== 'pendente');
          const faixa = (c: Cenario) => fmtFaixa(h.domicilios_faixa[c].min, h.domicilios_faixa[c].max);
          return (
            <div
              key={h.horizonte_dias}
              className="p-gutter-md rounded border border-light-outline-variant bg-light-surface-container-low flex items-center justify-between gap-gutter-sm"
            >
              <div className="flex flex-col gap-gutter-xs">
                <span className="font-headline text-title-md text-light-on-surface">
                  {rotuloHorizonte(h.horizonte_dias)} · Central {fmtMetros(h.nivel_central_m)}
                </span>
                <span
                  className="font-mono text-mono-md text-light-on-surface-variant tabular-nums"
                  title="Domicílios do nível mínimo ao máximo da faixa"
                >
                  <span className="whitespace-nowrap">Dique: {faixa('resiste')}</span> ·{' '}
                  <span className="whitespace-nowrap">Sem dique: {faixa('falha')}</span>
                </span>
                {revisadas.length > 0 && (
                  <span className="flex flex-wrap gap-gutter-xs">
                    {revisadas.map((c) => {
                      const status = h.previsoes[c]!.status;
                      return (
                        <span key={c} className={`px-gutter-sm py-gutter-xs rounded-full font-headline text-label-sm ${CLASSE_STATUS[status]}`}>
                          {NOME_CENARIO[c]}: {NOME_STATUS[status]}
                        </span>
                      );
                    })}
                  </span>
                )}
              </div>
              {onRevisar ? (
                <button
                  type="button"
                  onClick={() => onRevisar(h)}
                  className="min-h-10 px-gutter-md rounded border border-light-primary bg-light-surface-container-lowest text-light-primary font-headline text-label-md inline-flex items-center hover:bg-light-surface-container shrink-0"
                >
                  Revisar
                </button>
              ) : (
                <a
                  href="#validar-previsoes"
                  className="min-h-10 px-gutter-md rounded border border-light-primary bg-light-surface-container-lowest text-light-primary font-headline text-label-md inline-flex items-center hover:bg-light-surface-container shrink-0"
                >
                  Revisar
                </a>
              )}
            </div>
          );
        })}
      </div>
    </Cartao>
  );
}
