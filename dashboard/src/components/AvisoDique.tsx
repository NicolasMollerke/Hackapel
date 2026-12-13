import { casas } from '../lib/situacao';
import { rotuloHorizonte } from '../lib/formato';
import type { PainelResumo } from '../services/api';

type Props = { aviso: PainelResumo['aviso_dique'] };

/** Faixa amarela: aparece quando o cenário sem dique tem bem mais domicílios (critério no backend). */
export function AvisoDique({ aviso }: Props) {
  if (!aviso.ativo && !aviso.nota_modelo) return null;
  const quando = aviso.horizonte_dias === null ? '' : ` (${rotuloHorizonte(aviso.horizonte_dias).toLowerCase()})`;
  return (
    <div
      role="status"
      title={`Critério: ${aviso.criterio}`}
      className="w-full rounded-md bg-risk-attention-container text-on-risk-attention-container border border-risk-attention px-gutter-lg py-gutter-sm flex items-center gap-gutter-sm"
    >
      <span className="material-symbols-outlined text-title-lg shrink-0" aria-hidden="true">
        warning
      </span>
      <div className="flex flex-col gap-gutter-xs">
        {aviso.ativo && (
          <span className="font-headline text-title-md text-on-risk-attention-container">
            Atenção: a maior parte das casas depende dos diques: se um dique falhar,
            {' '}{casas(aviso.domicilios_falha)}; com a proteção funcionando, {casas(aviso.domicilios_resiste)}{quando}.
          </span>
        )}
        {aviso.nota_modelo && <span className="font-body text-label-sm">{aviso.nota_modelo}</span>}
      </div>
    </div>
  );
}
