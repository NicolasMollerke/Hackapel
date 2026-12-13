import { selecionar, useSelecao } from '../hooks/useSelecao';
import { EXPLICACAO_CENARIO, NOME_CENARIO_V2, rotuloHoras } from '../lib/cenarios';
import { NUM, TD, TH } from '../lib/estilos';
import { fmtDataHora, fmtFaixa, fmtInteiro, fmtMetros, fmtNivel } from '../lib/formato';
import { CLASSE_STATUS, NOME_STATUS } from '../lib/risco';
import { cenariosDaRodada } from '../lib/situacao';
import type { StatusPrevisao } from '../services/api';
import type { Rodada } from '../services/central';
import { CLASSE_CARTAO } from './Cartao';

type Props = { rodada: Rodada; filtro: StatusPrevisao | ''; onAbrir: (id: number, horas: number) => void };

/** Modo técnico: todos os prazos e cenários da rodada, com mediana e faixa. */
export function TabelaTecnica({ rodada, filtro, onAbrir }: Props) {
  const { horas, cenario } = useSelecao();
  const cenarios = cenariosDaRodada(rodada);
  return (
    <>
      <div className={`${CLASSE_CARTAO} overflow-x-auto`}>
        <table className="w-full border-collapse" style={{ minWidth: 220 + 100 * cenarios.length }}>
          <caption className="text-left font-body text-label-md text-light-on-surface-variant pb-gutter-sm">
            Domicílios atingidos: mediana da rodada. Em G aparece só a faixa P05–P95, porque ele não tem valor central.
          </caption>
          <thead>
            <tr className="border-b border-light-outline-variant">
              <th className={TH}>Prazo</th>
              <th className={TH}>Nível P50 (P05–P95)</th>
              {cenarios.map((c) => (
                <th key={c} className={TH} title={EXPLICACAO_CENARIO[c]}>
                  <span className="block text-title-md text-light-on-surface">{c}</span>
                  <span className="block text-label-sm">{NOME_CENARIO_V2[c]}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-light-surface-variant">
            {rodada.horizontes.map((h) => (
              <tr key={h.horizonte_horas}>
                <td className={`${TD} whitespace-nowrap`}>
                  <span className="block font-headline text-label-md">{rotuloHoras(h.horizonte_horas)}</span>
                  {h.alvo_em && <span className={`${NUM} text-light-on-surface-variant`}>{fmtDataHora(h.alvo_em)}</span>}
                </td>
                <td className={`${TD} ${NUM} whitespace-nowrap`} title={h.confiabilidade ?? undefined}>
                  {fmtMetros(h.nivel.p50)}
                  <span className="block text-light-on-surface-variant">{fmtNivel(h.nivel.p05)}–{fmtNivel(h.nivel.p95)}</span>
                </td>
                {cenarios.map((c) => {
                  const p = h.cenarios[c];
                  if (!p || (filtro && (p.status !== filtro || c === 'G'))) return <td key={c} className={TD}>—</td>;
                  const marcada = horas === h.horizonte_horas && cenario === c;
                  return (
                    <td key={c} className="p-gutter-xs align-top">
                      <button
                        type="button"
                        onClick={() => {
                          selecionar({ horas: h.horizonte_horas, cenario: c });
                          onAbrir(p.previsao_id, h.horizonte_horas);
                        }}
                        aria-label={`Abrir ${rotuloHoras(h.horizonte_horas)}, cenário ${c}, ${c === 'G' ? 'só faixa' : NOME_STATUS[p.status]}`}
                        className={`w-full min-h-14 rounded border px-gutter-sm py-gutter-xs text-left flex flex-col gap-gutter-xs hover:bg-light-surface-container focus-visible:outline-2 focus-visible:outline-light-primary ${
                          marcada ? 'border-light-primary border-2 bg-light-surface-container-low' : 'border-light-surface-variant'
                        }`}
                      >
                        <span className={NUM}>{c === 'G' ? fmtFaixa(p.domicilios.p05, p.domicilios.p95) : fmtInteiro(p.domicilios.p50)}</span>
                        <span className={`self-start rounded-full px-gutter-sm font-headline text-label-sm ${c === 'G' ? 'bg-light-surface-variant text-light-on-surface' : CLASSE_STATUS[p.status]}`}>
                          {c === 'G' ? 'Só faixa' : NOME_STATUS[p.status]}
                        </span>
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <details className={CLASSE_CARTAO}>
        <summary className="font-headline text-title-md cursor-pointer">Limites do modelo e confiança por prazo</summary>
        <ul className="list-disc pl-gutter-xl pt-gutter-sm font-body text-body-md text-light-on-surface-variant">
          {rodada.horizontes.filter((h) => h.confiabilidade).map((h) => (
            <li key={h.horizonte_horas}>
              {rotuloHoras(h.horizonte_horas)}: {h.confiabilidade}
              {h.cobertura_em_cheia !== null && ` (na cheia, a faixa acertou ${fmtInteiro(h.cobertura_em_cheia * 100)}% das vezes)`}
            </li>
          ))}
          {rodada.limites.map((l) => <li key={l}>{l}</li>)}
          {rodada.do_v1.length > 0 && <li>Ainda vêm do MARÉ v1: {rodada.do_v1.join(', ')}.</li>}
        </ul>
      </details>
    </>
  );
}
