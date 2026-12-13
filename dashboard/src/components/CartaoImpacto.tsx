import { rotuloCenario, rotuloHoras } from '../lib/cenarios';
import { fmtFaixa, fmtInteiro } from '../lib/formato';
import type { CodigoCenario } from '../services/api';
import type { HorizonteRodada } from '../services/central';
import { Cartao } from './Cartao';

type Props = { horizonte: HorizonteRodada; cenario: CodigoCenario; domicilios2024: number };

/** Domicílios no prazo e cenário escolhidos. Em G só existe a faixa. */
export function CartaoImpacto({ horizonte, cenario, domicilios2024 }: Props) {
  const c = horizonte.cenarios[cenario];
  return (
    <Cartao className="flex flex-col justify-between gap-gutter-xs">
      <span className="font-headline text-label-md text-light-on-surface-variant">
        Domicílios atingidos · {rotuloHoras(horizonte.horizonte_horas)}
      </span>
      {c ? (
        <div className="flex flex-col">
          <span className="font-mono text-display-lg-mobile text-light-on-surface tabular-nums">
            {cenario === 'G' ? fmtFaixa(c.domicilios.p05, c.domicilios.p95) : fmtInteiro(c.domicilios.p50)}
          </span>
          <span className="font-body text-label-sm text-light-on-surface-variant">
            {cenario === 'G'
              ? 'Faixa entre A e D, sem valor central'
              : `Mediana. Faixa de 90%: ${fmtFaixa(c.domicilios.p05, c.domicilios.p95)}`}
          </span>
        </div>
      ) : (
        <span className="font-body text-body-md">Cenário não calculado nesta rodada.</span>
      )}
      <span className="font-body text-label-sm text-light-on-surface-variant pt-gutter-xs border-t border-light-surface-variant">
        Se valer {rotuloCenario(cenario)}. Maio/2024: {fmtInteiro(domicilios2024)} cadastrados
      </span>
    </Cartao>
  );
}
