import { useState, type FormEvent } from 'react';

import { Glossario } from '../components/Ajuda';
import { CLASSE_CARTAO } from '../components/Cartao';
import { GraficoNivel } from '../components/GraficoNivel';
import { Cabecalho, Campo, Carga, Recado, Selo } from '../components/ui';
import { useCarregar } from '../hooks/useCarregar';
import { useAtualizar } from '../hooks/useNovidades';
import { useRodada } from '../hooks/useRodada';
import { NOME_REFERENCIA, rotuloHoras } from '../lib/cenarios';
import { baixarCsv } from '../lib/csv';
import { BOTAO, CAMPO, NUM, TD, TH } from '../lib/estilos';
import { fmtDataHora, fmtInteiro, fmtMetros, fmtNivel, numero } from '../lib/formato';
import { agoraLocal } from '../lib/formularios';
import { pode, useAgente } from '../lib/sessao';
import { ErroApi, getHistoricoRegua, informarRegua, type Referencia } from '../services/api';
import { getComparacao, getVariacoes, marcarSuspeita, type ParPrevisto } from '../services/monitoramento';

const REFERENCIAS = Object.keys(NOME_REFERENCIA) as Referencia[];
const QUALIDADE = { bruta: 'Automática, sem conferência', informada: 'Informada por agente', suspeita: 'Suspeita: fora das contas' };

function porPrazo(pares: ParPrevisto[]) {
  const grupos = new Map<number, ParPrevisto[]>();
  for (const p of pares) grupos.set(p.horizonte_horas, [...(grupos.get(p.horizonte_horas) ?? []), p]);
  return [...grupos].sort(([a], [b]) => a - b).map(([h, lista]) => {
    const medidos = lista.filter((p) => p.erro_m !== null);
    const media = (f: (p: ParPrevisto) => number) => medidos.reduce((s, p) => s + f(p), 0) / medidos.length;
    return {
      h, previsoes: lista.length, medidos: medidos.length,
      erro: medidos.length ? media((p) => Math.abs(p.erro_m!)) : null,
      vies: medidos.length ? media((p) => p.erro_m!) : null,
      dentro: medidos.filter((p) => p.dentro_da_faixa).length,
    };
  });
}

export function Regua() {
  const agente = useAgente();
  const [referencia, setReferencia] = useState<Referencia>('eclusa');
  const [dias, setDias] = useState(7);
  const [soManuais, setSoManuais] = useState(false);
  const carga = useCarregar(
    () => Promise.all([getHistoricoRegua(dias, referencia), getVariacoes(referencia), getComparacao(referencia)]),
    [referencia, dias],
  );
  useAtualizar(carga.recarregar);
  const [leituras, variacoes, pares] = carga.dados ?? [[], null, []];
  const { dados: rodada } = useRodada();
  const mesmaRegua = rodada?.rodada?.execucao.referencia === referencia ? rodada.rodada : null;

  const [nivel, setNivel] = useState('');
  const [quando, setQuando] = useState(agoraLocal);
  const [fonte, setFonte] = useState('');
  const [observacao, setObservacao] = useState('');
  const [marcando, setMarcando] = useState<number | null>(null);
  const [motivo, setMotivo] = useState('');
  const [erro, setErro] = useState<string | null>(null);
  const [feito, setFeito] = useState<string | null>(null);

  const tentar = async (acao: () => Promise<unknown>, ok: string) => {
    setErro(null);
    setFeito(null);
    try {
      await acao();
      setFeito(ok);
      carga.recarregar();
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.message : String(falha));
    }
  };
  const registrar = (e: FormEvent) => {
    e.preventDefault();
    void tentar(async () => {
      await informarRegua({ nivel_m: Number(nivel.replace(',', '.')), referencia, fonte: fonte.trim(), medido_em: new Date(quando).toISOString(), observacao: observacao.trim() || undefined });
      setNivel('');
      setObservacao('');
    }, 'Medição registrada.');
  };
  const lista = [...leituras].reverse().filter((l) => !soManuais || l.qualidade !== 'bruta');
  const resumo = porPrazo(pares);

  return (
    <>
      <Cabecalho titulo="Régua do canal" texto="Cada régua tem seu próprio zero. Níveis de réguas diferentes não se comparam, por isso a tela mostra uma por vez.">
        <Glossario />
        <Campo rotulo="Régua">
          <select value={referencia} onChange={(e) => setReferencia(e.target.value as Referencia)} className={CAMPO}>
            {REFERENCIAS.map((r) => <option key={r} value={r}>{NOME_REFERENCIA[r]}</option>)}
          </select>
        </Campo>
        <Campo rotulo="Período">
          <select value={dias} onChange={(e) => setDias(Number(e.target.value))} className={CAMPO}>
            {[2, 7, 30, 90, 365].map((d) => <option key={d} value={d}>{d} dias</option>)}
          </select>
        </Campo>
      </Cabecalho>
      {feito && <Recado tom="ok">{feito}</Recado>}
      {erro && <Recado tom="erro">{erro}</Recado>}

      <Carga carga={carga} altura="h-96">
        <section className="grid sm:grid-cols-3 xl:grid-cols-6 gap-gutter-md">
          <div className={`${CLASSE_CARTAO} sm:col-span-3 xl:col-span-1`}>
            <span className="font-headline text-label-md text-light-on-surface-variant">Última medição</span>
            <p className="font-headline text-title-lg">{variacoes?.ultima ? fmtMetros(variacoes.ultima.nivel_m) : 'Nenhuma'}</p>
            <span className="font-body text-label-sm">{fmtDataHora(variacoes?.ultima?.medido_em)}</span>
          </div>
          {variacoes?.variacoes.map((v) => (
            <div key={v.horas} className={CLASSE_CARTAO}>
              <span className="font-headline text-label-md text-light-on-surface-variant">Em {v.horas} h</span>
              <p className="font-headline text-title-lg">{v.variacao_m === null ? '—' : `${v.variacao_m > 0 ? '+' : v.variacao_m < 0 ? '−' : ''}${fmtNivel(Math.abs(v.variacao_m))} m`}</p>
              <span className="font-body text-label-sm">{v.variacao_m === null ? 'sem medição nesse horário' : v.variacao_m > 0 ? 'subindo' : v.variacao_m < 0 ? 'baixando' : 'estável'}</span>
            </div>
          ))}
        </section>

        <section className={`${CLASSE_CARTAO} flex flex-col gap-gutter-sm`}>
          <h2 className="font-headline text-title-lg">Nível na régua {NOME_REFERENCIA[referencia]}</h2>
          <GraficoNivel
            leituras={leituras}
            horizontes={mesmaRegua?.horizontes}
            linhas={mesmaRegua?.cota_atencao_m ? [{ valor: mesmaRegua.cota_atencao_m, rotulo: 'cota de atenção usada pelo modelo' }] : []}
            altura={320}
          />
          {!mesmaRegua && <p className="font-body text-label-md text-light-on-surface-variant">A última previsão usa outra régua, então não aparece aqui.</p>}
        </section>

        <div className="grid lg:grid-cols-12 gap-gutter-lg items-start">
          <section className={`${CLASSE_CARTAO} lg:col-span-7 overflow-x-auto`}>
            <h2 className="font-headline text-title-lg">Previsto e medido</h2>
            <p className="font-body text-body-md text-light-on-surface-variant pb-gutter-sm">Previsões das rodadas anteriores contra a medição no horário previsto, com até 30 min de diferença.</p>
            {pares.length === 0 ? (
              <p className="font-body text-body-md">Nenhuma previsão com esta régua.</p>
            ) : (
              <>
                <table className="w-full border-collapse">
                  <thead><tr className="border-b border-light-outline-variant">{['Prazo', 'Previsões', 'Já medidas', 'Erro médio', 'Viés', 'Dentro da faixa'].map((c) => <th key={c} className={TH}>{c}</th>)}</tr></thead>
                  <tbody className="divide-y divide-light-surface-variant">
                    {resumo.map((r) => (
                      <tr key={r.h}>
                        <td className={TD}>{rotuloHoras(r.h)}</td>
                        <td className={`${TD} ${NUM}`}>{r.previsoes}</td>
                        <td className={`${TD} ${NUM}`}>{r.medidos}</td>
                        {r.medidos === 0 ? (
                          <td className={TD} colSpan={3}>aguardando observações</td>
                        ) : (
                          <>
                            <td className={`${TD} ${NUM}`}>{fmtInteiro(r.erro! * 100)} cm</td>
                            <td className={`${TD} ${NUM}`}>{r.vies! > 0 ? '+' : ''}{fmtInteiro(r.vies! * 100)} cm</td>
                            <td className={`${TD} ${NUM}`}>{r.dentro} de {r.medidos}</td>
                          </>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
                <button type="button" className={`${BOTAO.secundario} mt-gutter-sm`} onClick={() => baixarCsv(`previsto-medido-${referencia}`,
                  ['rodada', 'emitida_em', 'prazo_h', 'alvo_em', 'p05_m', 'p50_m', 'p95_m', 'medido_m', 'erro_m', 'dentro_da_faixa'],
                  pares.map((p) => [p.execucao_id, p.emitida_em, p.horizonte_horas, p.alvo_em, p.p05, p.p50, p.p95, p.observado_m, p.erro_m, p.dentro_da_faixa]))}>
                  Baixar CSV
                </button>
              </>
            )}
          </section>

          <section className={`${CLASSE_CARTAO} lg:col-span-5 flex flex-col gap-gutter-md`}>
            <h2 className="font-headline text-title-lg">Registrar medição</h2>
            {!pode(agente, 'revisao') ? (
              <Recado>Seu perfil só consulta. Para registrar, entre com um perfil de revisão.</Recado>
            ) : (
              <form onSubmit={registrar} className="flex flex-col gap-gutter-md">
                <div className="grid sm:grid-cols-2 gap-gutter-md">
                  <Campo rotulo={`Nível na régua ${NOME_REFERENCIA[referencia]} (m)`}><input required type="number" step="0.01" min="0.01" max="9.99" value={nivel} onChange={(e) => setNivel(e.target.value)} className={CAMPO} /></Campo>
                  <Campo rotulo="Medido em"><input required type="datetime-local" value={quando} onChange={(e) => setQuando(e.target.value)} className={CAMPO} /></Campo>
                </div>
                <Campo rotulo="Quem mediu"><input required value={fonte} maxLength={120} onChange={(e) => setFonte(e.target.value)} className={CAMPO} /></Campo>
                <Campo rotulo="Observação"><input value={observacao} maxLength={500} onChange={(e) => setObservacao(e.target.value)} className={CAMPO} /></Campo>
                <button type="submit" className={`${BOTAO.primario} self-start`}>Registrar</button>
                <p className="font-body text-label-md text-light-on-surface-variant">Fica registrado no nome de {agente.nome}. O modelo usa a medição na próxima rodada.</p>
              </form>
            )}
          </section>
        </div>

        <section className={`${CLASSE_CARTAO} flex flex-col gap-gutter-sm`}>
          <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
            <h2 className="font-headline text-title-lg">Medições ({lista.length})</h2>
            <div className="flex flex-wrap items-center gap-gutter-md">
              <label className="inline-flex items-center gap-gutter-sm min-h-11 font-body text-body-md"><input type="checkbox" checked={soManuais} onChange={(e) => setSoManuais(e.target.checked)} className="w-4 h-4" />Sem as automáticas</label>
              <button type="button" className={BOTAO.secundario} onClick={() => baixarCsv(`regua-${referencia}`, ['medido_em', 'nivel_m', 'regua', 'fonte', 'qualidade', 'observacao', 'recebida_em'],
                lista.map((l) => [l.medido_em, numero(l.nivel_m), l.referencia, l.fonte, l.qualidade, l.observacao, l.recebida_em]))}>Baixar CSV</button>
            </div>
          </div>
          <div className="max-h-96 overflow-auto" tabIndex={0} role="region" aria-label="Tabela de medições">
            <table className="w-full border-collapse min-w-[720px]">
              <thead className="sticky top-0 bg-light-surface-container-lowest"><tr className="border-b border-light-outline-variant">{['Medido em', 'Nível', 'Fonte', 'Qualidade', ''].map((c) => <th key={c} className={TH}>{c}</th>)}</tr></thead>
              <tbody className="divide-y divide-light-surface-variant">
                {lista.slice(0, 300).map((l) => (
                  <tr key={l.id}>
                    <td className={`${TD} whitespace-nowrap`}>{fmtDataHora(l.medido_em)}</td>
                    <td className={`${TD} ${NUM}`}>{fmtMetros(l.nivel_m)}</td>
                    <td className={TD}>{l.fonte}{l.observacao && <span className="block text-label-md text-light-on-surface-variant">{l.observacao}</span>}</td>
                    <td className={TD}>{l.qualidade === 'suspeita' ? <Selo className="bg-risk-attention-container text-on-risk-attention-container">{QUALIDADE.suspeita}</Selo> : l.qualidade ? QUALIDADE[l.qualidade] : 'Não informada'}</td>
                    <td className={TD}>
                      {l.qualidade !== 'suspeita' && pode(agente, 'revisao') && (marcando === l.id ? (
                        <form className="flex gap-gutter-xs" onSubmit={(e) => { e.preventDefault(); void tentar(() => marcarSuspeita(l.id, motivo), 'Medição marcada como suspeita.'); setMarcando(null); setMotivo(''); }}>
                          <input required minLength={3} autoFocus aria-label="Motivo" placeholder="Motivo" value={motivo} onChange={(e) => setMotivo(e.target.value)} className={CAMPO} />
                          <button type="submit" className={BOTAO.secundario}>Marcar</button>
                        </form>
                      ) : (
                        <button type="button" onClick={() => setMarcando(l.id)} className="min-h-11 underline font-body text-label-md">Marcar como suspeita</button>
                      ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {lista.length > 300 && <p className="font-body text-label-md">Mostrando as 300 mais recentes. O CSV traz todas.</p>}
        </section>
      </Carga>
    </>
  );
}
