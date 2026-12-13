import { useState } from 'react';

import { CLASSE_CARTAO } from '../components/Cartao';
import { Cabecalho, Campo, Carga, Recado, Selo } from '../components/ui';
import { ValidacaoRetroativa } from '../components/ValidacaoRetroativa';
import { useAcao } from '../hooks/useAcao';
import { useCarregar } from '../hooks/useCarregar';
import { useAtualizar, type EstadoNovidades } from '../hooks/useNovidades';
import { rotuloHoras } from '../lib/cenarios';
import { baixarCsv } from '../lib/csv';
import { BOTAO, CAMPO, NUM, TD, TH } from '../lib/estilos';
import { fmtDataHora, fmtInteiro, fmtMetros } from '../lib/formato';
import { cobertura } from '../lib/retroativa';
import { pode, useAgente } from '../lib/sessao';
import { semJargao } from '../lib/situacao';
import { getAprendizado, getTarefa, pedirTarefa, trocarModelo, type BlocoHistorico, type Comparacao, type Modelo, type Operacao, type TipoTarefa } from '../services/aprendizado';

const PRAZOS = [1, 3, 6, 12, 24, 48, 72, 168];
const COR = { modelo: '#2A5CA8', persistencia: '#B8652A' }; // conferidas para daltonismo e contraste no branco
const cm = (v: number | null | undefined) => (v === null || v === undefined ? '—' : `${v.toLocaleString('pt-BR', { maximumFractionDigits: 1 })} cm`);
const comSinal = (v: number) => `${v > 0 ? '+' : ''}${cm(v)}`;
const pct = (v: number | null | undefined) => (v === null || v === undefined ? '—' : `${fmtInteiro(v * 100)}%`);
const AGUARDANDO = 'aguardando observações';
const AMOSTRA_MINIMA = 30;

export function Aprendizado({ novidades }: { novidades: EstadoNovidades }) {
  const carga = useCarregar(() => Promise.all([getAprendizado(), getTarefa()]), []);
  useAtualizar(carga.recarregar);
  const [d, estado] = carga.dados ?? [null, null];
  const op = d?.operacao ?? null;
  return (
    <>
      <Cabecalho titulo="Aprendizado do modelo" texto="Compara o que o modelo previu com o que a régua mediu depois. O modelo só muda quando uma pessoa decide." />
      <Carga carga={carga} altura="h-96">
        {d && (
          <>
            <Executar ligado={!!estado?.ligado} op={op} novidades={novidades} />
            <section aria-labelledby="t-operacao" className="flex flex-col gap-gutter-md">
              <h2 id="t-operacao" className="font-headline text-title-lg">Em operação (previsões gravadas antes do fato)</h2>
              {op ? <EmOperacao op={op} /> : <Recado tom="atencao">Este servidor não tem os arquivos do aprendizado do MARÉ v2.</Recado>}
            </section>
            {d.retroativa && <ValidacaoRetroativa r={d.retroativa} />}
            {op && <Versoes op={op} ligado={!!estado?.ligado} decisoes={d.decisoes} onMudou={carga.recarregar} />}
            <Historico blocos={d.historico} confianca={d.confianca} />
            {d.execucoes.length > 0 && (
              <details className={CLASSE_CARTAO}>
                <summary className="font-headline text-title-md py-gutter-sm cursor-pointer">Últimos registros do aprendizado</summary>
                <ul className="divide-y divide-light-surface-variant font-body text-body-md">
                  {d.execucoes.map((e) => <li key={e.quando} className="py-gutter-sm">{fmtDataHora(e.quando)}: {e.status === 'ok' ? 'completo' : `parcial. ${e.avisos.join('; ')}`}</li>)}
                </ul>
              </details>
            )}
          </>
        )}
      </Carga>
    </>
  );
}

function Executar({ ligado, op, novidades }: { ligado: boolean; op: Operacao | null; novidades: EstadoNovidades }) {
  const agente = useAgente();
  const { ocupado, erro, executar } = useAcao(novidades.conferir);
  const rodando = novidades.dados?.tarefa?.situacao === 'em_andamento';
  const pedir = (tipo: TipoTarefa) => () => void executar(() => pedirTarefa(tipo), 'Começou');
  const falta = op?.treino ? op.treino.minimo - op.treino.dias_novos : 0;
  if (!ligado) return <Recado>A rodada vem do agendamento diário. Este servidor não roda o modelo.</Recado>;
  if (!pode(agente, 'publicacao')) return null;
  return (
    <section className={`${CLASSE_CARTAO} flex flex-col gap-gutter-sm`}>
      <h2 className="font-headline text-title-lg">Executar agora</h2>
      <p className="font-body text-body-md text-light-on-surface-variant">Roda neste computador, uma execução por vez. Busca dados públicos da ANA e da previsão do tempo e não publica nada. A rodada diária agendada continua igual.</p>
      <div className="flex flex-wrap gap-gutter-sm">
        <button type="button" disabled={ocupado || rodando} className={BOTAO.primario} onClick={pedir('rodada')}>Rodar o modelo</button>
        <button type="button" disabled={ocupado || rodando} className={BOTAO.secundario} onClick={pedir('aprendizado')}>Só registrar medições</button>
        {pode(agente, 'administracao') && <button type="button" disabled={ocupado || rodando || falta > 0} className={BOTAO.secundario} onClick={pedir('candidato')}>Treinar candidato</button>}
      </div>
      {op?.treino && falta > 0 && <p className="font-body text-label-md">Treinar um candidato pede {op.treino.minimo} dias de medições novas desde o último treino. Há {op.treino.dias_novos}.</p>}
      {erro && <Recado tom="erro">{erro}</Recado>}
    </section>
  );
}

function Numero({ rotulo, valor, texto }: { rotulo: string; valor: string; texto?: string }) {
  return (
    <div className={CLASSE_CARTAO}>
      <span className="font-headline text-label-md text-light-on-surface-variant">{rotulo}</span>
      <p className="font-headline text-title-lg break-words">{valor}</p>
      {texto && <span className="font-body text-label-sm">{texto}</span>}
    </div>
  );
}

function EmOperacao({ op }: { op: Operacao }) {
  const m = op.modelos?.ativo;
  const obs = op.observacoes;
  const prazos = Object.entries(m?.desempenho ?? {});
  const degradados = prazos.filter(([, p]) => p.degradado);
  return (
    <>
      <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-gutter-md">
        <Numero rotulo="Previsões gravadas" valor={fmtInteiro(op.previsoes_gravadas)} texto={m?.ultima_emissao ? `a última em ${fmtDataHora(m.ultima_emissao)}` : undefined} />
        <Numero rotulo="Já comparadas com a régua" valor={op.pares ? fmtInteiro(op.pares) : AGUARDANDO} texto={!op.pares && obs?.proximo_alvo ? `a primeira previsão é para ${fmtDataHora(obs.proximo_alvo)}` : 'mesma régua: Eclusa'} />
        <Numero rotulo="Medições guardadas" valor={fmtInteiro(obs?.total)} texto={obs?.ate ? `até ${fmtDataHora(obs.ate)}` : undefined} />
        <Numero rotulo="Atualizado em" valor={fmtDataHora(op.gerado_em)} />
      </div>
      {degradados.length > 0 && (
        <Recado tom="atencao">O modelo está pior do que na validação em {degradados.map(([h, p]) => `${rotuloHoras(Number(h))} (${p.motivos.join(' e ')})`).join('; ')}. Vale conferir a régua e, se for o caso, treinar um candidato.</Recado>
      )}
      {m && <TabelaOperacao m={m} nivelAlto={op.nivel_alto_m ?? 1.5} />}
    </>
  );
}

function TabelaOperacao({ m, nivelAlto }: { m: Modelo; nivelAlto: number }) {
  return (
    <div className={`${CLASSE_CARTAO} overflow-x-auto`} tabIndex={0} role="region" aria-label="Desempenho em operação por prazo">
      <table className="w-full border-collapse min-w-[860px]">
        <caption className="text-left font-body text-label-md text-light-on-surface-variant pb-gutter-sm">
          Modelo {m.id}. Nível alto: {fmtMetros(nivelAlto)} ou mais na régua da Eclusa; “não previstos” são as vezes em que o nível ficou alto e a previsão central não.
        </caption>
        <thead>
          <tr className="border-b border-light-outline-variant">
            {['Prazo', 'Comparadas', 'Erro médio', 'Repetir a leitura atual', 'Viés', 'Dentro da faixa', 'Erro com nível alto', 'Não previstos'].map((c) => <th key={c} className={TH}>{c}</th>)}
          </tr>
        </thead>
        <tbody className="divide-y divide-light-surface-variant">
          {PRAZOS.map((h) => {
            const p = m.desempenho[h];
            return (
              <tr key={h}>
                <td className={`${TD} whitespace-nowrap`}>{rotuloHoras(h)}{p?.degradado && <Selo className="ml-gutter-xs bg-risk-attention-container text-on-risk-attention-container">Piorou</Selo>}</td>
                <td className={`${TD} ${NUM}`}>{p?.pares ?? 0}</td>
                {!p ? <td className={TD} colSpan={6}>{AGUARDANDO}</td> : (
                  <>
                    <td className={`${TD} ${NUM}`}>{cm(p.MAE_cm)}</td>
                    <td className={`${TD} ${NUM}`}>{cm(p.persistencia_cm)}</td>
                    <td className={`${TD} ${NUM}`}>{comSinal(p.vies_cm)}</td>
                    <td className={`${TD} ${NUM}`}>{cobertura(p.cobertura90, p.pares, AMOSTRA_MINIMA)}</td>
                    <td className={`${TD} ${NUM}`}>{p.nivel_alto.pares ? cm(p.nivel_alto.MAE_cm) : 'sem cheia'}</td>
                    <td className={`${TD} ${NUM}`}>{p.nivel_alto.pares ? `${p.nivel_alto.nao_previstos} de ${p.nivel_alto.pares}` : '—'}</td>
                  </>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function CartaoModelo({ titulo, m }: { titulo: string; m: Modelo | null | undefined }) {
  return (
    <div className={`${CLASSE_CARTAO} flex flex-col gap-gutter-xs`}>
      <h3 className="font-headline text-title-md">{titulo}</h3>
      {!m ? <p className="font-body text-body-md">Nenhum</p> : (
        <dl className="grid grid-cols-[auto_1fr] gap-x-gutter-md gap-y-gutter-xs font-body text-body-md">
          {[['Versão', m.id], ['Treinado com dados até', fmtDataHora(m.treinado_ate)], ['Neste papel desde', fmtDataHora(m.desde)], ['Previsões', `${fmtInteiro(m.previsoes)}, ${fmtInteiro(m.pares)} comparadas`]].map(([r, v]) => (
            <div key={r} className="contents"><dt className="text-light-on-surface-variant">{r}</dt><dd className="min-w-0 break-words">{v}</dd></div>
          ))}
        </dl>
      )}
    </div>
  );
}

function Comparar({ c }: { c: Comparacao }) {
  if (c.situacao === 'coletando') {
    return <Recado>Coletando: {c.dias} de {c.minimo} dias em que os dois previram o mesmo horário e a régua já mediu. Antes disso não dá para promover.</Recado>;
  }
  return (
    <div className="flex flex-col gap-gutter-sm">
      <Recado tom={c.contra?.length ? 'atencao' : 'ok'}>
        {c.contra?.length ? `As regras não permitem promover: ${c.contra.join('; ')}.` : 'O candidato atende às regras. A promoção é uma decisão sua.'} Em {c.dias} dias, o erro dele foi {pct(c.razao_erro)} do erro do ativo. {c.aviso}
      </Recado>
      {!!c.eventos?.length && (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse min-w-[600px]">
            <caption className="text-left font-body text-label-md pb-gutter-xs">Cada cheia separada, sempre depois do treino dos dois</caption>
            <thead><tr className="border-b border-light-outline-variant">{['Cheia', 'Pico', 'Erro do ativo', 'Erro do candidato', 'Não previstos (ativo, candidato)'].map((x) => <th key={x} className={TH}>{x}</th>)}</tr></thead>
            <tbody className="divide-y divide-light-surface-variant">
              {c.eventos.map((e) => (
                <tr key={e.inicio}>
                  <td className={TD}>{fmtDataHora(e.inicio.replace(' ', 'T') + '-03:00')}</td><td className={`${TD} ${NUM}`}>{fmtMetros(e.pico)}</td>
                  <td className={`${TD} ${NUM}`}>{cm(e.ativo_cm)}</td><td className={`${TD} ${NUM}`}>{cm(e.candidato_cm)}</td><td className={`${TD} ${NUM}`}>{e.nao_previstos_ativo}, {e.nao_previstos_candidato}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function Versoes({ op, ligado, decisoes, onMudou }: { op: Operacao; ligado: boolean; decisoes: { quando: string; acao: string; de: string | null; para: string; por: string; motivo: string }[]; onMudou: () => void }) {
  const agente = useAgente();
  const { ocupado, erro, feito, executar } = useAcao(onMudou);
  const [motivo, setMotivo] = useState('');
  const podePromover = !!op.comparacao?.situacao.startsWith('recomendar');
  const podeVoltar = decisoes.some((d) => d.acao === 'promover' && d.para === op.ativo);
  const trocar = (acao: 'promover' | 'reverter') => async () => {
    if (await executar(() => trocarModelo(acao, motivo.trim()), acao === 'promover' ? 'Candidato promovido. Vale a partir da próxima rodada.' : 'Versão anterior de volta. Vale a partir da próxima rodada.')) setMotivo('');
  };
  return (
    <section aria-labelledby="t-versoes" className="flex flex-col gap-gutter-md">
      <h2 id="t-versoes" className="font-headline text-title-lg">Versões do modelo</h2>
      <div className="grid md:grid-cols-2 gap-gutter-md">
        <CartaoModelo titulo="Ativo: é o que aparece na central" m={op.modelos?.ativo} />
        <CartaoModelo titulo="Candidato: prevê em paralelo, sem aparecer" m={op.modelos?.candidato} />
      </div>
      {op.comparacao && <Comparar c={op.comparacao} />}
      {ligado && pode(agente, 'administracao') && (podePromover || podeVoltar) && (
        <div className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
          <Campo rotulo="Motivo da troca" ajuda="Fica no histórico com o seu nome."><input value={motivo} maxLength={500} onChange={(e) => setMotivo(e.target.value)} className={CAMPO} /></Campo>
          <div className="flex flex-wrap gap-gutter-sm">
            {podePromover && <button type="button" disabled={ocupado || motivo.trim().length < 3} className={BOTAO.primario} onClick={trocar('promover')}>Promover o candidato</button>}
            {podeVoltar && <button type="button" disabled={ocupado || motivo.trim().length < 3} className={BOTAO.secundario} onClick={trocar('reverter')}>Voltar à versão anterior</button>}
          </div>
        </div>
      )}
      {feito && <Recado tom="ok">{feito}</Recado>}
      {erro && <Recado tom="erro">{erro}</Recado>}
      {decisoes.length === 0 ? <p className="font-body text-body-md text-light-on-surface-variant">Nenhuma troca de versão até agora.</p> : (
        <ul className={`${CLASSE_CARTAO} divide-y divide-light-surface-variant font-body text-body-md`}>
          {decisoes.map((d) => <li key={d.quando + d.acao} className="py-gutter-sm">{fmtDataHora(d.quando)}: {d.por}, {d.acao} ({d.de ?? 'nenhum'} → {d.para}). {d.motivo}</li>)}
        </ul>
      )}
    </section>
  );
}

function Barra({ valor, max, cor }: { valor: number; max: number; cor: string }) {
  return (
    <span className="flex items-center gap-gutter-sm">
      <span className="h-2.5 rounded-r shrink-0" style={{ width: `${(valor / max) * 9}rem`, background: cor }} aria-hidden="true" />
      <span className={`${NUM} whitespace-nowrap`}>{cm(valor)}</span>
    </span>
  );
}

function Historico({ blocos, confianca }: { blocos: BlocoHistorico[]; confianca: Record<string, string> }) {
  const [escolhido, setEscolhido] = useState(0);
  const b = blocos[escolhido];
  if (!b) return null;
  const max = Math.max(...b.prazos.flatMap((p) => [p.erro_cm, p.persistencia_cm]));
  return (
    <details className={CLASSE_CARTAO}>
      <summary className="font-headline text-title-md py-gutter-sm cursor-pointer">Testes feitos no desenvolvimento do modelo</summary>
    <section aria-labelledby="t-historico" className="flex flex-col gap-gutter-md">
      <div className="flex flex-wrap items-end justify-between gap-gutter-md">
        <div className="max-w-2xl">
          <h2 id="t-historico" className="font-headline text-title-lg">Cheias que o modelo não viu no treino</h2>
          <p className="font-body text-body-md text-light-on-surface-variant">Teste feito antes da operação, com a previsão do tempo arquivada da época. Não são previsões emitidas pela central.</p>
        </div>
        <div className="flex flex-wrap items-end gap-gutter-sm">
          <Campo rotulo="Teste">
            <select value={escolhido} onChange={(e) => setEscolhido(Number(e.target.value))} className={CAMPO}>
              {blocos.map((x, i) => <option key={x.evento + x.recorte} value={i}>{x.evento}: {x.nivel_alto ? `só ${x.recorte}` : 'período todo'}</option>)}
            </select>
          </Campo>
          <button type="button" className={BOTAO.secundario} onClick={() => baixarCsv('validacao-historica', ['teste', 'recorte', 'prazo_h', 'n', 'erro_cm', 'persistencia_cm', 'vies_cm', 'erro_pico_cm', 'cobertura'],
            blocos.flatMap((x) => x.prazos.map((p) => [x.evento, x.recorte, p.horas, p.n, p.erro_cm, p.persistencia_cm, p.vies_cm, p.erro_pico_cm, p.cobertura])))}>Baixar CSV</button>
        </div>
      </div>
      <div className="flex flex-wrap gap-gutter-md font-headline text-label-sm">
        {([['Modelo', COR.modelo], ['Repetir a leitura atual', COR.persistencia]] as const).map(([r, c]) => (
          <span key={r} className="inline-flex items-center gap-gutter-xs"><span className="w-4 h-2.5 rounded-r" style={{ background: c }} aria-hidden="true" />{r}</span>
        ))}
      </div>
      <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Validação histórica por prazo">
        <table className="w-full border-collapse min-w-[860px]">
          <thead><tr className="border-b border-light-outline-variant">{['Prazo', 'Erro médio', 'Viés', 'Erro no pico', 'Dentro da faixa', 'O que se pode esperar'].map((c) => <th key={c} className={TH}>{c}</th>)}</tr></thead>
          <tbody className="divide-y divide-light-surface-variant">
            {b.prazos.map((p) => (
              <tr key={p.horas}>
                <td className={`${TD} whitespace-nowrap`}>{rotuloHoras(p.horas)}<span className="block text-label-sm text-light-on-surface-variant">{fmtInteiro(p.n)} casos</span></td>
                <td className={TD}>
                  <span className="sr-only">Modelo: </span><Barra valor={p.erro_cm} max={max} cor={COR.modelo} />
                  <span className="sr-only">Repetir a leitura atual: </span><Barra valor={p.persistencia_cm} max={max} cor={COR.persistencia} />
                </td>
                <td className={`${TD} ${NUM} whitespace-nowrap`}>{comSinal(p.vies_cm)}</td>
                <td className={`${TD} ${NUM} whitespace-nowrap`}>{p.erro_pico_cm === null ? '—' : comSinal(p.erro_pico_cm)}</td>
                <td className={`${TD} ${NUM}`}>{pct(p.cobertura)}</td>
                <td className={TD}>{semJargao(confianca[p.horas] ?? '—')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
    </details>
  );
}
