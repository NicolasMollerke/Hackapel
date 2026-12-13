import { rotuloHoras } from '../lib/cenarios';
import { fmtDataHora, fmtInteiro, fmtMetros, fmtNivel } from '../lib/formato';
import type { HorizonteRodada } from '../services/central';
import { Cartao } from './Cartao';

/** Nível previsto em UM prazo: os três números são do mesmo horário. */
export function CartaoFaixa({ horizonte, cota }: { horizonte: HorizonteRodada; cota: number | null }) {
  const { p05, p50, p95 } = horizonte.nivel;
  const colunas: [string, string][] = [['Limite baixo', fmtNivel(p05)], ['Provável', fmtNivel(p50)], ['Limite alto', fmtMetros(p95)]];
  return (
    <Cartao className="flex flex-col justify-between gap-gutter-xs">
      <span className="font-headline text-label-md text-light-on-surface-variant">
        Nível previsto · {rotuloHoras(horizonte.horizonte_horas)}
      </span>
      <div className="flex items-end justify-between gap-gutter-xs py-gutter-xs">
        {colunas.map(([rotulo, valor]) => (
          <div key={rotulo} className="flex flex-col">
            <span className="font-headline text-label-sm text-light-on-surface-variant">{rotulo}</span>
            <span className="font-headline text-title-lg text-light-on-surface tabular-nums whitespace-nowrap">{valor}</span>
          </div>
        ))}
      </div>
      <span className="font-body text-label-sm text-light-on-surface-variant pt-gutter-xs border-t border-light-surface-variant">
        Para {fmtDataHora(horizonte.alvo_em)}
        {horizonte.prob_atencao !== null && cota !== null && ` · ${fmtInteiro(horizonte.prob_atencao * 100)}% de chance de passar de ${fmtMetros(cota)}`}
      </span>
    </Cartao>
  );
}
