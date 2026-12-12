import { fmtMetros, fmtNivel } from '../lib/formato';
import type { HorizonteResumo } from '../services/api';
import { Cartao } from './Cartao';

type Props = { horizontes: HorizonteResumo[] };

/** Faixa de 1 a 3 dias: o menor mínimo, o central (persistência) e o maior máximo. */
export function CartaoFaixa({ horizontes }: Props) {
  const futuros = horizontes.filter((h) => h.horizonte_dias >= 1 && h.horizonte_dias <= 3);
  const min = futuros.length ? Math.min(...futuros.map((h) => h.nivel_min_m)) : null;
  const max = futuros.length ? Math.max(...futuros.map((h) => h.nivel_max_m)) : null;
  const central = (futuros[0] ?? horizontes[0])?.nivel_central_m ?? null;
  return (
    <Cartao className="flex flex-col justify-between gap-gutter-xs">
      <span className="font-headline text-label-md text-light-on-surface-variant">Faixa prevista (1 a 3 dias)</span>
      <div className="flex items-end justify-between gap-gutter-xs py-gutter-xs">
        <div className="flex flex-col">
          <span className="font-headline text-label-sm text-light-on-surface-variant">mín</span>
          <span className="font-mono text-title-lg text-light-on-surface tabular-nums whitespace-nowrap">{fmtNivel(min)}</span>
        </div>
        <div className="flex flex-col">
          <span className="font-headline text-label-sm text-light-primary">central</span>
          <span className="font-mono text-title-lg text-light-primary tabular-nums whitespace-nowrap">{fmtNivel(central)}</span>
        </div>
        <div className="flex flex-col">
          <span className="font-headline text-label-sm text-risk-prepare">máx</span>
          <span className="font-mono text-title-lg text-risk-prepare tabular-nums whitespace-nowrap">{fmtMetros(max)}</span>
        </div>
      </div>
      <span className="font-body text-label-sm text-light-on-surface-variant pt-gutter-xs border-t border-light-surface-variant">
        Valor central = régua de hoje (persistência)
      </span>
    </Cartao>
  );
}
