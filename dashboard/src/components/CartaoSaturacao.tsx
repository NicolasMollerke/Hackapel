import { fmtInteiro, primeiraMaiuscula, virgulaDecimal } from '../lib/formato';
import type { PainelResumo } from '../services/api';
import { Cartao } from './Cartao';

type Props = { saturacao: PainelResumo['saturacao'] };

export function CartaoSaturacao({ saturacao }: Props) {
  const janelas: [string, number | null][] = [
    ['7 dias', saturacao.chuva_7d_mm],
    ['30 dias', saturacao.chuva_30d_mm],
    ['60 dias', saturacao.chuva_60d_mm],
  ];
  return (
    <Cartao className="flex flex-col gap-gutter-sm">
      <div className="flex items-center justify-between gap-gutter-sm">
        <h2 className="font-headline text-title-md text-light-on-surface">Saturação do solo</h2>
        <span className="flex items-center gap-gutter-sm">
          {saturacao.alerta && (
            <span className="px-gutter-sm py-gutter-xs rounded-full bg-risk-prepare text-on-risk-prepare font-headline text-label-sm">
              Alerta
            </span>
          )}
          <span className="material-symbols-outlined text-title-lg text-light-primary" aria-hidden="true">
            water_drop
          </span>
        </span>
      </div>
      {saturacao.erro ? (
        <span className="font-body text-label-sm text-light-on-surface-variant">
          Não calculada nesta rodada: {saturacao.erro}
        </span>
      ) : (
        <>
          <div className="grid grid-cols-3 gap-gutter-md">
            {janelas.map(([rotulo, valor]) => (
              <div
                key={rotulo}
                className="p-gutter-sm rounded bg-light-surface-container-low border border-light-outline-variant flex flex-col"
              >
                <span className="font-headline text-label-sm text-light-on-surface-variant">{rotulo}</span>
                <span className="font-headline text-title-md text-light-on-surface tabular-nums">{fmtInteiro(valor)} mm</span>
              </div>
            ))}
          </div>
          {saturacao.regra && (
            <span className="font-body text-label-sm text-light-on-surface-variant">
              {primeiraMaiuscula(virgulaDecimal(saturacao.regra))}.
            </span>
          )}
        </>
      )}
    </Cartao>
  );
}
