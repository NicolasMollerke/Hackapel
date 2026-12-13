import { NUM, TD, TH } from '../lib/estilos';
import { fmtInteiro } from '../lib/formato';
import type { Diferenca, Diferencas } from '../services/central';

const decimal = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 });
const comSinal = (v: number, texto: string) => (v > 0 ? `+${texto}` : v < 0 ? `−${texto}` : '0');

function Linha({ rotulo, d, unidade = '' }: { rotulo: string; d: Diferenca; unidade?: string }) {
  const fmt = (v: number) => (unidade ? decimal.format(v) : fmtInteiro(v));
  // Diferença entre os valores que aparecem na tela, para a conta fechar a olho.
  const casas = unidade ? 100 : 1;
  const dif = (Math.round(d.depois * casas) - Math.round(d.antes * casas)) / casas;
  return (
    <tr>
      <td className={TD}>{rotulo}</td>
      <td className={`${TD} ${NUM}`}>{fmt(d.antes)}{unidade}</td>
      <td className={`${TD} ${NUM}`}>{fmt(d.depois)}{unidade}</td>
      <td className={`${TD} ${NUM}`}>{comSinal(dif, `${fmt(Math.abs(dif))}${unidade}`)}</td>
      <td className={`${TD} ${NUM}`}>
        {d.percentual === null ? 'sem base' : comSinal(d.percentual, `${decimal.format(Math.abs(d.percentual))}%`)}
      </td>
    </tr>
  );
}

/** Comparação de dois impactos condicionais (ajuste ou simulação). */
export function TabelaDiferencas({ d, antes, depois }: { d: Diferencas; antes: string; depois: string }) {
  const { entram, saem } = d.infraestrutura;
  return (
    <div className="flex flex-col gap-gutter-sm">
      <div className="overflow-x-auto">
        <table className="w-full border-collapse">
          <thead>
            <tr className="border-b border-light-outline-variant">
              <th className={TH}>Medida</th>
              <th className={TH}>{antes}</th>
              <th className={TH}>{depois}</th>
              <th className={TH}>Diferença</th>
              <th className={TH}>Variação</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-light-surface-variant">
            <Linha rotulo="Domicílios atingidos" d={d.domicilios} />
            <Linha rotulo="Área alagada" d={d.area_km2} unidade=" km²" />
            {d.microrregioes.slice(0, 5).map((m) => (
              <Linha key={m.codigo} rotulo={m.nome} d={m} />
            ))}
          </tbody>
        </table>
      </div>
      <p className="font-body text-label-md text-light-on-surface-variant">
        {d.microrregioes.length > 5 && `Mais ${d.microrregioes.length - 5} microrregiões mudam. `}
        Infraestrutura: {entram.length ? `passam a ser atingidos ${entram.join(', ')}` : 'nenhum ponto novo atingido'}
        {saem.length ? `; deixam de ser ${saem.join(', ')}` : ''}.
      </p>
    </div>
  );
}
