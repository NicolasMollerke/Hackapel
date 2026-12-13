import { selecionar, useSelecao } from '../hooks/useSelecao';
import { CENARIOS, rotuloCenario, rotuloHoras } from '../lib/cenarios';
import { CAMPO } from '../lib/estilos';
import type { CodigoCenario } from '../services/api';
import type { ExecucaoCentral, Rodada } from '../services/central';
import { SeletorRodada } from './SeletorRodada';
import { Campo } from './ui';

/** Rodada, prazo e cenário: valem para a tela inteira e continuam os mesmos ao trocar de tela. */
export function FiltroPrevisao({ rodadas, rodada }: { rodadas: ExecucaoCentral[]; rodada: Rodada | null }) {
  const { horas, cenario } = useSelecao();
  return (
    <>
      <SeletorRodada rodadas={rodadas} />
      <Campo rotulo="Prazo">
        <select value={horas} onChange={(e) => selecionar({ horas: Number(e.target.value) })} className={CAMPO}>
          {(rodada?.horizontes ?? []).map((h) => (
            <option key={h.horizonte_horas} value={h.horizonte_horas}>{rotuloHoras(h.horizonte_horas)}</option>
          ))}
        </select>
      </Campo>
      <Campo rotulo="Cenário dos diques">
        <select value={cenario} onChange={(e) => selecionar({ cenario: e.target.value as CodigoCenario })} className={CAMPO}>
          {CENARIOS.map((c) => <option key={c} value={c}>{rotuloCenario(c)}</option>)}
        </select>
      </Campo>
    </>
  );
}
