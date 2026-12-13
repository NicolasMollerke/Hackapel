import { useState } from 'react';

import { rotuloHoras } from '../lib/cenarios';
import { baixarCsv } from '../lib/csv';
import { BOTAO, CAMPO, NUM, TD, TH } from '../lib/estilos';
import { fmtDataHora, fmtInteiro, fmtMetros } from '../lib/formato';
import { cobertura, ganhaEm, pontos, type Versao } from '../lib/retroativa';
import type { PeriodoRetro, Retroativa } from '../services/aprendizado';
import { Ajuda } from './Ajuda';
import { CLASSE_CARTAO } from './Cartao';
import { GraficoCheia } from './GraficoCheia';
import { Campo, Recado } from './ui';

const COR = { modelo: '#2A5CA8', persistencia: '#B8652A' }; // as mesmas da tela Aprendizado
const cm = (v: number | null) => (v === null ? '—' : `${v.toLocaleString('pt-BR', { maximumFractionDigits: 1 })} cm`);
const comSinal = (v: number) => (Math.abs(v) < 0.05 ? '0 cm' : `${v > 0 ? '+' : ''}${cm(v)}`);
const data = (iso: string) => iso.split('-').reverse().join('/');
const lista = (hs: number[]) => (hs.length ? hs.map(rotuloHoras).join(', ') : 'nenhum prazo');
const REGUA: Record<string, string> = { porto: 'régua do Porto', eclusa: 'régua da Eclusa' };
const VERSAO: Record<Versao, string> = { ativo: 'Modelo ativo', candidato: 'Modelo candidato' };

function Barra({ valor, max, cor, nome }: { valor: number; max: number; cor: string; nome: string }) {
  return (
    <span className="flex items-center gap-gutter-sm">
      <span className="sr-only">{nome}: </span>
      <span className="h-2.5 rounded-r shrink-0" style={{ width: `${(valor / max) * 8}rem`, background: cor }} aria-hidden="true" />
      <span className={`${NUM} whitespace-nowrap`}>{cm(valor)}</span>
    </span>
  );
}

/** O que o modelo teria previsto em cada dia de 2024 a 2026, com o que se sabia naquele dia. */
export function ValidacaoRetroativa({ r }: { r: Retroativa }) {
  const [versao, setVersao] = useState<Versao>('ativo');
  const [cheia, setCheia] = useState(r.series[r.series.length - 1]?.id ?? '');
  const [prazo, setPrazo] = useState('24');
  const [periodo, setPeriodo] = useState(r.periodos[0]?.id ?? '');
  const serie = r.series.find((s) => s.id === cheia);
  const p = r.periodos.find((x) => x.id === periodo);
  const antecedencia = `${prazo} h`;
  return (
    <section aria-labelledby="t-retro" className="flex flex-col gap-gutter-md">
      <div>
        <h2 id="t-retro" className="font-headline text-title-lg">Validação retroativa (o que o modelo teria previsto)</h2>
        <p className="font-body text-body-md text-light-on-surface-variant max-w-3xl">
          Refizemos a previsão de cada dia com dados, de 2024 a 2026, usando só o que existia naquele dia: o nível medido até ali e a previsão do tempo já publicada. Depois comparamos com a régua. Não são previsões emitidas pela central e não entram nas contas da operação.
        </p>
        <Ajuda sobre="como a validação retroativa foi feita">
          O modelo foi treinado de novo em cada corte no tempo, sempre com dados anteriores às previsões. {r.sem_dados} {r.dentro_do_treino.motivo} {r.ressalva} Modelo ativo: {r.receitas.ativo}. Candidato: {r.receitas.candidato}. Contas de {fmtDataHora(r.gerado_em)}.
        </Ajuda>
      </div>

      <div className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md min-w-0`}>
        <div className="flex flex-wrap items-end justify-between gap-gutter-md">
          <h3 className="font-headline text-title-md">Previsto e medido nas cheias</h3>
          <div className="flex flex-wrap items-end gap-gutter-sm">
            <Campo rotulo="Cheia"><select value={cheia} onChange={(e) => setCheia(e.target.value)} className={CAMPO}>{r.series.map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}</select></Campo>
            <Campo rotulo="Previsto com"><select value={prazo} onChange={(e) => setPrazo(e.target.value)} className={CAMPO}>{Object.keys(serie?.prazos ?? {}).map((h) => <option key={h} value={h}>{h} h de antecedência</option>)}</select></Campo>
            <Campo rotulo="Modelo"><select value={versao} onChange={(e) => setVersao(e.target.value as Versao)} className={CAMPO}>{(['ativo', 'candidato'] as const).map((v) => <option key={v} value={v}>{VERSAO[v]}</option>)}</select></Campo>
          </div>
        </div>
        {serie && <GraficoCheia key={cheia + prazo + versao} pontos={pontos(serie.prazos[prazo] ?? [], versao)} nivelAlto={r.nivel_alto_m} antecedencia={antecedencia} titulo={`${serie.nome}, ${REGUA[serie.regua] ?? serie.regua}, ${VERSAO[versao].toLowerCase()}`} />}
      </div>

      {p && <Prazos r={r} p={p} versao={versao} periodo={periodo} onPeriodo={setPeriodo} />}
    </section>
  );
}

function Prazos({ r, p, versao, periodo, onPeriodo }: { r: Retroativa; p: PeriodoRetro; versao: Versao; periodo: string; onPeriodo: (id: string) => void }) {
  const max = Math.max(...p.prazos.flatMap((x) => [x[versao].erro_cm, x.persistencia.erro_cm]));
  const csv = () => baixarCsv('validacao-retroativa', ['periodo', 'modelo', 'prazo_h', 'comparacoes', 'erro_cm', 'repetir_leitura_cm', 'vies_cm', 'dentro_da_faixa', 'erro_nivel_alto_cm', 'nao_previstos', 'comparacoes_nivel_alto'],
    r.periodos.flatMap((q) => q.prazos.flatMap((x) => (['ativo', 'candidato'] as const).map((v) => [q.nome, v, x.h, x.n, x[v].erro_cm, x.persistencia.erro_cm, x[v].vies_cm, x[v].cobertura, x[v].erro_alto_cm, x[v].nao_previstos, x.n_alto]))));
  return (
    <div className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md min-w-0`}>
      <div className="flex flex-wrap items-end justify-between gap-gutter-md">
        <div>
          <h3 className="font-headline text-title-md">Erro por prazo: {VERSAO[versao].toLowerCase()}</h3>
          <p className="font-body text-body-md text-light-on-surface-variant">{fmtInteiro(p.emissoes)} previsões refeitas, de {data(p.de)} a {data(p.ate)}{p.regua ? `, ${REGUA[p.regua] ?? p.regua}` : ', réguas do Porto e da Eclusa'}.</p>
        </div>
        <div className="flex flex-wrap items-end gap-gutter-sm">
          <Campo rotulo="Período"><select value={periodo} onChange={(e) => onPeriodo(e.target.value)} className={CAMPO}>{r.periodos.map((x) => <option key={x.id} value={x.id}>{x.nome}</option>)}</select></Campo>
          <button type="button" className={BOTAO.secundario} onClick={csv}>Baixar CSV</button>
        </div>
      </div>
      <p className="font-body text-body-md">
        Errou menos que repetir a leitura atual em: <strong>{lista(ganhaEm(p.prazos, versao))}</strong>. Só com o nível alto: <strong>{lista(ganhaEm(p.prazos.filter((x) => x.n_alto >= r.minimo_amostra), versao, 'erro_alto_cm'))}</strong>. Onde o prazo não aparece, a leitura da régua acertou mais que a previsão.
      </p>
      <div className="flex flex-wrap gap-gutter-md font-headline text-label-md">
        {([['Modelo', COR.modelo], ['Repetir a leitura atual', COR.persistencia]] as const).map(([n, c]) => (
          <span key={n} className="inline-flex items-center gap-gutter-xs"><span className="w-4 h-2.5 rounded-r" style={{ background: c }} aria-hidden="true" />{n}</span>
        ))}
      </div>
      <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Validação retroativa por prazo">
        <table className="w-full border-collapse min-w-[820px]">
          <caption className="text-left font-body text-label-md text-light-on-surface-variant pb-gutter-sm">
            Nível alto: {fmtMetros(r.nivel_alto_m)} ou mais. Viés positivo: previu acima do medido. “Não previstos”: o nível ficou alto e o nível provável não dizia isso.
          </caption>
          <thead><tr className="border-b border-light-outline-variant">{['Prazo', 'Comparações', 'Erro médio', 'Viés', 'Dentro da faixa', 'Erro com nível alto', 'Não previstos'].map((c) => <th key={c} className={TH}>{c}</th>)}</tr></thead>
          <tbody className="divide-y divide-light-surface-variant">
            {p.prazos.map((x) => {
              const m = x[versao];
              return (
                <tr key={x.h}>
                  <td className={`${TD} whitespace-nowrap`}>{rotuloHoras(x.h)}</td>
                  <td className={`${TD} ${NUM}`}>{fmtInteiro(x.n)}</td>
                  <td className={TD}><Barra nome="Modelo" valor={m.erro_cm} max={max} cor={COR.modelo} /><Barra nome="Repetir a leitura atual" valor={x.persistencia.erro_cm} max={max} cor={COR.persistencia} /></td>
                  <td className={`${TD} ${NUM} whitespace-nowrap`}>{comSinal(m.vies_cm)}</td>
                  <td className={`${TD} ${NUM}`}>{cobertura(m.cobertura, x.n, r.minimo_amostra)}</td>
                  <td className={`${TD} ${NUM}`}>{x.n_alto === 0 ? 'sem nível alto' : x.n_alto < r.minimo_amostra ? 'amostra pequena' : <>{cm(m.erro_alto_cm)}<span className="block text-label-md">repetir: {cm(x.persistencia.erro_alto_cm)}</span></>}</td>
                  <td className={`${TD} ${NUM}`}>{x.n_alto ? `${m.nao_previstos} de ${fmtInteiro(x.n_alto)}` : '—'}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {r.dentro_do_treino.previsoes > 0 && <Recado>{fmtInteiro(r.dentro_do_treino.previsoes)} previsões caíram no período de treino e ficaram fora destas contas.</Recado>}
    </div>
  );
}
