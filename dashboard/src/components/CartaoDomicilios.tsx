import { fmtInteiro } from '../lib/formato';
import type { PainelResumo } from '../services/api';
import { Cartao } from './Cartao';

type Props = { hoje: PainelResumo['domicilios_hoje']; referencia: PainelResumo['referencia_2024'] };

export function CartaoDomicilios({ hoje, referencia }: Props) {
  return (
    <Cartao className="flex flex-col justify-between gap-gutter-xs">
      <span className="font-headline text-label-md text-light-on-surface-variant">Domicílios atingidos hoje</span>
      <div className="grid grid-cols-2 gap-gutter-md py-gutter-xs">
        <div className="flex flex-col">
          <span className="font-headline text-label-sm text-light-on-surface-variant">Dique funcionando</span>
          <span className="font-mono text-headline-md text-light-on-surface tabular-nums">{fmtInteiro(hoje.resiste)}</span>
        </div>
        <div className="flex flex-col">
          <span className="font-headline text-label-sm text-risk-prepare">Sem dique</span>
          <span className="font-mono text-headline-md text-risk-prepare tabular-nums">{fmtInteiro(hoje.falha)}</span>
        </div>
      </div>
      <span className="font-mono text-label-sm text-light-on-surface-variant pt-gutter-xs border-t border-light-surface-variant tabular-nums">
        Maio/2024: {fmtInteiro(referencia.domicilios)} domicílios
      </span>
    </Cartao>
  );
}
