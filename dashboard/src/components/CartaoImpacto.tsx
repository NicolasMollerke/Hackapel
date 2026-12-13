import { rotuloCenario } from '../lib/cenarios';
import { fmtFaixa, fmtInteiro } from '../lib/formato';
import { casas, domicilios, nomePrazo } from '../lib/situacao';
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
        Casas em risco · {nomePrazo(horizonte.horizonte_horas)}
      </span>
      {c ? (
        <div className="flex flex-col">
          <span className="font-headline text-headline-md text-light-on-surface first-letter:uppercase">
            {cenario === 'G' && 'até '}{casas(domicilios(horizonte, cenario))}
          </span>
          <span className="font-body text-label-sm text-light-on-surface-variant">
            {cenario === 'G'
              ? 'Estado dos diques desconhecido: fica entre A e D'
              : `9 em cada 10 vezes: de ${fmtFaixa(c.domicilios.p05, c.domicilios.p95)}`}
          </span>
        </div>
      ) : (
        <span className="font-body text-body-md">Cenário não calculado nesta rodada.</span>
      )}
      <span className="font-body text-label-sm text-light-on-surface-variant pt-gutter-xs border-t border-light-surface-variant">
        Só vale neste cenário: {rotuloCenario(cenario)}. Maio/2024: {fmtInteiro(domicilios2024)} cadastrados
      </span>
    </Cartao>
  );
}
