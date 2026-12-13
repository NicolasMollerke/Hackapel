import { fmtHora, fmtMetros, fmtNivel } from '../lib/formato';
import { GATILHO_SATURACAO_M } from '../lib/risco';
import { NOME_REFERENCIA } from '../lib/cenarios';
import type { PainelResumo } from '../services/api';
import { Cartao } from './Cartao';

type Props = { regua: PainelResumo['regua']; referencia: PainelResumo['referencia_2024'] };

export function CartaoRegua({ regua, referencia }: Props) {
  return (
    <Cartao className="flex flex-col justify-between gap-gutter-xs">
      <div className="flex items-center justify-between gap-gutter-sm">
        <span className="font-headline text-label-md text-light-on-surface-variant">Régua do Canal São Gonçalo</span>
      </div>
      <div className="flex items-baseline gap-gutter-sm">
        <span className="font-mono text-display-lg-mobile text-light-on-surface tabular-nums">{fmtMetros(regua.valor_m)}</span>
        <span className="font-mono text-mono-md text-light-on-surface-variant tabular-nums">{regua.medido_em ? fmtHora(regua.medido_em) : 'horário não registrado'}</span>
      </div>
      <span className="font-body text-label-sm text-light-on-surface-variant">
        {regua.origem === 'leitura'
          ? regua.fonte ?? 'Fonte não informada'
          : `${regua.fonte ?? 'Fonte não informada'} (leitura usada na previsão)`}
        {regua.referencia ? ` · régua ${NOME_REFERENCIA[regua.referencia]}` : ' · régua não informada'}
      </span>
      <div className="pt-gutter-xs border-t border-light-surface-variant flex flex-col gap-gutter-xs">
        <span className="font-mono text-label-sm text-light-on-surface tabular-nums whitespace-nowrap tracking-tight">
          Gatilho de saturação: {fmtNivel(GATILHO_SATURACAO_M).replace(/0$/, '')} m
        </span>
        <span className="font-mono text-label-sm text-light-on-surface-variant tabular-nums whitespace-nowrap tracking-tight">
          Pico de maio/2024: {fmtMetros(referencia.regua_m)}
        </span>
      </div>
    </Cartao>
  );
}
