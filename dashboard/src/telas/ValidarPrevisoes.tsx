import { useState } from 'react';

import { CLASSE_CARTAO } from '../components/Cartao';
import { PainelPrevisao } from '../components/PainelPrevisao';
import { SeletorRodada } from '../components/SeletorRodada';
import { Cabecalho, Campo, Carga, Recado, Vazio } from '../components/ui';
import { useRodada } from '../hooks/useRodada';
import { selecionar, useSelecao } from '../hooks/useSelecao';
import { CENARIOS, EXPLICACAO_CENARIO, NOME_CENARIO_V2, NOME_REFERENCIA, rotuloHoras } from '../lib/cenarios';
import { CAMPO, NUM, TD, TH } from '../lib/estilos';
import { fmtDataHora, fmtFaixa, fmtInteiro, fmtMetros, fmtNivel } from '../lib/formato';
import { CLASSE_STATUS, NOME_STATUS } from '../lib/risco';
import type { StatusPrevisao } from '../services/api';

const STATUS: StatusPrevisao[] = ['pendente', 'aprovada', 'ajustada', 'rejeitada'];

/** A rodada inteira em uma grade: 9 prazos por 7 cenários. Cada casa é uma previsão, revisada sozinha. */
export function ValidarPrevisoes({ onRevisada }: { onRevisada: () => void }) {
  const [versao, setVersao] = useState(0);
  const carga = useRodada(versao);
  const { horas, cenario } = useSelecao();
  const [filtro, setFiltro] = useState<StatusPrevisao | ''>('');
  const [aberta, setAberta] = useState<{ id: number; horas: number } | null>(null);
  const rodada = carga.dados?.rodada ?? null;
  const emRevisao = rodada?.horizontes.find((h) => h.horizonte_horas === aberta?.horas);

  return (
    <>
      <Cabecalho
        titulo="Validar previsões"
        texto="Cada casa é uma previsão e é decidida sozinha. Aprovar não publica: a publicação do mapa e dos avisos é outro passo."
      >
        {carga.dados && <SeletorRodada rodadas={carga.dados.rodadas} />}
        <Campo rotulo="Situação">
          <select value={filtro} onChange={(e) => setFiltro(e.target.value as StatusPrevisao | '')} className={CAMPO}>
            <option value="">Todas</option>
            {STATUS.map((s) => <option key={s} value={s}>{NOME_STATUS[s]}</option>)}
          </select>
        </Campo>
      </Cabecalho>

      <Carga carga={carga} altura="h-96">
        {!rodada ? (
          <Vazio titulo="Nenhuma rodada com sucesso ainda" />
        ) : (
          <>
            <p className="font-body text-body-md text-light-on-surface">
              Emitida em {fmtDataHora(rodada.execucao.iniciada_em)} com a régua em {fmtMetros(rodada.execucao.regua_m)}
              {rodada.execucao.referencia ? ` (${NOME_REFERENCIA[rodada.execucao.referencia]})` : ''}, medida em{' '}
              {rodada.execucao.regua_medida_em ? fmtDataHora(rodada.execucao.regua_medida_em) : 'horário não registrado'}.
            </p>
            {rodada.avisos.length > 0 && <Recado tom="atencao">{rodada.avisos.join(' ')}</Recado>}
            <div className={`${CLASSE_CARTAO} overflow-x-auto`}>
              <table className="w-full border-collapse min-w-[960px]">
                <caption className="text-left font-body text-label-md text-light-on-surface-variant pb-gutter-sm">
                  Domicílios atingidos: mediana da rodada. Em G aparece só a faixa P05–P95, porque ele não tem valor central.
                </caption>
                <thead>
                  <tr className="border-b border-light-outline-variant">
                    <th className={TH}>Prazo</th>
                    <th className={TH}>Nível P50 (P05–P95)</th>
                    {CENARIOS.map((c) => (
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
                        <span className={`${NUM} text-light-on-surface-variant`}>{fmtDataHora(h.alvo_em)}</span>
                      </td>
                      <td className={`${TD} ${NUM} whitespace-nowrap`} title={h.confiabilidade ?? undefined}>
                        {fmtMetros(h.nivel.p50)}
                        <span className="block text-light-on-surface-variant">{fmtNivel(h.nivel.p05)}–{fmtNivel(h.nivel.p95)}</span>
                      </td>
                      {CENARIOS.map((c) => {
                        const p = h.cenarios[c];
                        if (!p || (filtro && (p.status !== filtro || c === 'G'))) return <td key={c} className={TD}>—</td>;
                        const marcada = horas === h.horizonte_horas && cenario === c;
                        return (
                          <td key={c} className="p-gutter-xs align-top">
                            <button
                              type="button"
                              onClick={() => {
                                selecionar({ horas: h.horizonte_horas, cenario: c });
                                setAberta({ id: p.previsao_id, horas: h.horizonte_horas });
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
        )}
      </Carga>

      {aberta && emRevisao && (
        <PainelPrevisao
          key={aberta.id}
          previsaoId={aberta.id}
          horizonte={emRevisao}
          onFechar={() => setAberta(null)}
          onRevisada={() => {
            setVersao((v) => v + 1);
            onRevisada();
          }}
        />
      )}
    </>
  );
}
