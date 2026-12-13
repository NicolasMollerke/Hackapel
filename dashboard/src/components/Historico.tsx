import { useCarregar } from '../hooks/useCarregar';
import { descreverEvento } from '../lib/eventos';
import { fmtDataHora } from '../lib/formato';
import { getAuditoria } from '../services/operacoes';

/** Eventos de um item, do mais recente para o mais antigo. `versao` muda quando o item muda. */
export function Historico({ entidade, id, versao }: { entidade: string; id: number; versao: number | string }) {
  const { dados, erro } = useCarregar(() => getAuditoria({ entidade, entidade_id: String(id) }), [entidade, id, versao]);
  if (erro) return <p role="alert" className="font-body text-label-md">Histórico: {erro.message}</p>;
  return (
    <ol className="flex flex-col gap-gutter-xs">
      {(dados ?? []).map((e) => (
        <li key={e.id} className="font-body text-label-md">
          <span className="tabular-nums">{fmtDataHora(e.quando)}</span> · {e.agente_nome}: {descreverEvento(e)}
        </li>
      ))}
    </ol>
  );
}
