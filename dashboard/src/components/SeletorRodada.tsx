import { selecionar, useSelecao } from '../hooks/useSelecao';
import { formatoAntigo } from '../lib/ajuste';
import { CAMPO } from '../lib/estilos';
import { fmtDataHora } from '../lib/formato';
import type { ExecucaoCentral } from '../services/central';
import { Campo } from './ui';

export function SeletorRodada({ rodadas }: { rodadas: ExecucaoCentral[] }) {
  const { rodada } = useSelecao();
  const validas = rodadas.filter((r) => r.status === 'sucesso');
  return (
    <Campo rotulo="Rodada">
      <select value={rodada ?? ''} onChange={(e) => selecionar({ rodada: Number(e.target.value) || null })} className={CAMPO}>
        <option value="">Mais recente{validas[0] ? ` (${fmtDataHora(validas[0].iniciada_em)}${formatoAntigo(validas[0]) ? ', formato antigo' : ''})` : ''}</option>
        {validas.slice(1).map((r) => (
          <option key={r.id} value={r.id} disabled={r.limpa_em !== null}>
            {fmtDataHora(r.iniciada_em)} · #{r.id}{r.limpa_em ? ' (só resumo)' : formatoAntigo(r) ? ' (formato antigo)' : ''}
          </option>
        ))}
      </select>
    </Campo>
  );
}
