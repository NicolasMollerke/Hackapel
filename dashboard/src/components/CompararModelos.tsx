import { rotuloHoras } from '../lib/cenarios';
import { NUM, TD, TH } from '../lib/estilos';
import { cobertura, contra } from '../lib/retroativa';
import type { Operacao, Retroativa } from '../services/aprendizado';
import { CLASSE_CARTAO } from './Cartao';
import { Recado } from './ui';

const cm = (v: number | null) => (v === null ? '—' : `${v.toLocaleString('pt-BR', { maximumFractionDigits: 1 })} cm`);

/** Candidato ao lado do ativo nas duas cheias, com a recomendação e o motivo. */
export function CompararModelos({ r, promocao }: { r: Retroativa; promocao: NonNullable<Operacao['promocao']> }) {
  const cheias = r.periodos.filter((p) => p.regua);
  return (
    <div className="flex flex-col gap-gutter-md min-w-0">
      <Recado tom={promocao.pode ? 'ok' : 'atencao'}>
        <strong>{promocao.pode ? 'Pode promover.' : 'Não promova.'}</strong> {promocao.pode ? 'O candidato' : 'Motivos: o candidato'} {promocao.motivos.join('; ')}.
        {promocao.base === 'retroativa' && ' Conclusão da validação retroativa; quando houver 60 dias de operação, vale a operação.'}
      </Recado>
      {cheias.map((p) => (
        <div key={p.id} className={`${CLASSE_CARTAO} overflow-x-auto`} tabIndex={0} role="region" aria-label={`Candidato e ativo: ${p.nome}`}>
          <table className="w-full border-collapse min-w-[760px]">
            <caption className="text-left pb-gutter-sm"><span className="font-headline text-title-md">{p.nome}</span><span className="block font-body text-label-md text-light-on-surface-variant">Erro médio no período todo, e só com o nível alto entre parênteses. Menor é melhor.</span></caption>
            <thead><tr className="border-b border-light-outline-variant">{['Prazo', 'Modelo ativo', 'Candidato', 'Repetir a leitura atual', 'Candidato contra o ativo', 'Dentro da faixa (ativo, candidato)'].map((c) => <th key={c} className={TH}>{c}</th>)}</tr></thead>
            <tbody className="divide-y divide-light-surface-variant">
              {p.prazos.map((x) => (
                <tr key={x.h}>
                  <td className={`${TD} whitespace-nowrap`}>{rotuloHoras(x.h)}</td>
                  {[x.ativo, x.candidato, x.persistencia].map((m, i) => <td key={i} className={`${TD} ${NUM} whitespace-nowrap`}>{cm(m.erro_cm)} ({cm(m.erro_alto_cm)})</td>)}
                  <td className={`${TD} ${NUM} whitespace-nowrap`}>{contra(x.candidato.erro_cm, x.ativo.erro_cm)} ({contra(x.candidato.erro_alto_cm, x.ativo.erro_alto_cm)})</td>
                  <td className={`${TD} ${NUM} whitespace-nowrap`}>{cobertura(x.ativo.cobertura, x.n, r.minimo_amostra)}, {cobertura(x.candidato.cobertura, x.n, r.minimo_amostra)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
    </div>
  );
}
