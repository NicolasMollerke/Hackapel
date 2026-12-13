import { useState, type FormEvent } from 'react';

import { Glossario } from '../components/Ajuda';
import { CLASSE_CARTAO } from '../components/Cartao';
import { Cabecalho, Campo, Carga, Recado, Selo, Vazio } from '../components/ui';
import { useCarregar } from '../hooks/useCarregar';
import { rotuloCenario } from '../lib/cenarios';
import { baixarCsv } from '../lib/csv';
import { BOTAO, CAMPO, TD, TH } from '../lib/estilos';
import { fmtDataHora, fmtInteiro } from '../lib/formato';
import { agoraLocal } from '../lib/formularios';
import { pode, useAgente } from '../lib/sessao';
import { ErroApi } from '../services/api';
import { getDiques, informarDiques, type EstadoDique } from '../services/monitoramento';

const NOME: Record<EstadoDique, string> = {
  operando: 'Operando',
  parcial: 'Proteção parcial',
  excedida: 'Água passando por cima',
  falha_informada: 'Falha vista em campo',
  desconhecido: 'Desconhecido',
};
const pct = (v: number | null) => (v === null ? 'Não informado' : `${fmtInteiro(v * 100)}%`);

export function Diques() {
  const agente = useAgente();
  const carga = useCarregar(getDiques, []);
  const [diques, setDiques] = useState<EstadoDique>('operando');
  const [bombas, setBombas] = useState('');
  const [fonte, setFonte] = useState('');
  const [quando, setQuando] = useState(agoraLocal);
  const [validade, setValidade] = useState('12');
  const [observacoes, setObservacoes] = useState('');
  const [simulado, setSimulado] = useState(false);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [feito, setFeito] = useState<string | null>(null);

  const enviar = async (e: FormEvent) => {
    e.preventDefault();
    setOcupado(true);
    setErro(null);
    setFeito(null);
    try {
      await informarDiques({
        diques, bombas_fracao: bombas === '' ? null : Number(bombas) / 100, fonte: fonte.trim(), registrado_em: new Date(quando).toISOString(),
        validade_h: Number(validade), observacoes: observacoes.trim() || null, simulado,
      });
      setFeito(simulado ? 'Exercício registrado. Ele não muda o estado vigente.' : 'Registro salvo. A próxima rodada do modelo já usa esta informação.');
      setObservacoes('');
      carga.recarregar();
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.message : String(falha));
    } finally {
      setOcupado(false);
    }
  };
  const v = carga.dados?.vigente;
  const historico = carga.dados?.historico ?? [];

  return (
    <>
      <Cabecalho titulo="Diques e bombas" texto="O sistema nunca deduz uma falha: vale só o que alguém viu e informou, com fonte e horário. Informação vencida volta a desconhecida.">
        <Glossario />
      </Cabecalho>
      <Carga carga={carga}>
        {v && (
          <div className="grid lg:grid-cols-12 gap-gutter-lg items-start">
            <section className={`${CLASSE_CARTAO} lg:col-span-5 flex flex-col gap-gutter-md`}>
              <h2 className="font-headline text-title-lg">Estado que vale agora</h2>
              <p className="font-headline text-display-lg-mobile text-light-on-surface">{NOME[v.diques]}</p>
              <dl className="grid grid-cols-2 gap-gutter-md font-body text-body-md">
                <div><dt className="text-label-sm text-light-on-surface-variant">Bombas funcionando</dt><dd>{pct(v.bombas_fracao_disponivel)}</dd></div>
                <div><dt className="text-label-sm text-light-on-surface-variant">Cenário correspondente</dt><dd>{rotuloCenario(v.cenario)}</dd></div>
                <div><dt className="text-label-sm text-light-on-surface-variant">Visto em</dt><dd>{fmtDataHora(v.registrado_em)}</dd></div>
                <div><dt className="text-label-sm text-light-on-surface-variant">Fonte</dt><dd>{v.fonte ?? '—'}</dd></div>
              </dl>
              {v.avisos.map((a) => <Recado key={a} tom="atencao">Último registro não vale mais: {a}.</Recado>)}
              {v.diques === 'desconhecido' && v.avisos.length === 0 && <Recado>Ninguém informou o estado. O modelo mostra a faixa entre A e D.</Recado>}
            </section>

            <section className={`${CLASSE_CARTAO} lg:col-span-7 flex flex-col gap-gutter-md`}>
              <h2 className="font-headline text-title-lg">Novo registro</h2>
              {!pode(agente, 'revisao') ? (
                <Recado>Seu perfil só consulta. Para registrar, entre com um perfil de revisão.</Recado>
              ) : (
                <form onSubmit={enviar} className="flex flex-col gap-gutter-md">
                  <div className="grid sm:grid-cols-2 gap-gutter-md">
                    <Campo rotulo="Estado dos diques">
                      <select value={diques} onChange={(e) => setDiques(e.target.value as EstadoDique)} className={CAMPO}>
                        {(Object.keys(NOME) as EstadoDique[]).map((d) => <option key={d} value={d}>{NOME[d]}</option>)}
                      </select>
                    </Campo>
                    <Campo rotulo="Bombas funcionando (%)">
                      <input type="number" min="0" max="100" step="1" value={bombas} placeholder="Não informado" onChange={(e) => setBombas(e.target.value)} className={CAMPO} />
                    </Campo>
                    <Campo rotulo="Visto em">
                      <input required type="datetime-local" value={quando} onChange={(e) => setQuando(e.target.value)} className={CAMPO} />
                    </Campo>
                    <Campo rotulo="Vale por">
                      <select value={validade} onChange={(e) => setValidade(e.target.value)} className={CAMPO}>
                        {[3, 6, 12, 24, 48].map((h) => <option key={h} value={h}>{h} horas</option>)}
                      </select>
                    </Campo>
                  </div>
                  <Campo rotulo="Fonte"><input required minLength={3} maxLength={200} value={fonte} placeholder="Quem viu e onde" onChange={(e) => setFonte(e.target.value)} className={CAMPO} /></Campo>
                  <Campo rotulo="Observações"><textarea rows={2} maxLength={2000} value={observacoes} onChange={(e) => setObservacoes(e.target.value)} className={CAMPO} /></Campo>
                  <label className="inline-flex items-center gap-gutter-sm min-h-11 font-body text-body-md">
                    <input type="checkbox" checked={simulado} onChange={(e) => setSimulado(e.target.checked)} className="w-4 h-4" />
                    É um exercício (não vale como estado real)
                  </label>
                  <button type="submit" disabled={ocupado} className={`${BOTAO.primario} self-start`}>{ocupado ? 'Salvando…' : 'Registrar'}</button>
                </form>
              )}
              {feito && <Recado tom="ok">{feito}</Recado>}
              {erro && <Recado tom="erro">{erro}</Recado>}
            </section>
          </div>
        )}

        {historico.length === 0 ? (
          <Vazio icone="history" titulo="Nenhum registro até agora" />
        ) : (
          <section className={`${CLASSE_CARTAO} overflow-x-auto`}>
            <div className="flex flex-wrap items-center justify-between gap-gutter-sm pb-gutter-sm">
              <h2 className="font-headline text-title-lg">Histórico</h2>
              <button
                type="button"
                className={BOTAO.secundario}
                onClick={() => baixarCsv('diques', ['id', 'visto_em', 'diques', 'bombas_pct', 'fonte', 'validade_h', 'observacoes', 'exercicio', 'registrado_por', 'registrado_em'],
                  historico.map((r) => [r.id, r.registrado_em, NOME[r.diques], r.bombas_fracao === null ? null : r.bombas_fracao * 100, r.fonte, r.validade_h, r.observacoes, r.simulado, r.agente_nome, r.criado_em]))}
              >
                Baixar CSV
              </button>
            </div>
            <table className="w-full border-collapse min-w-[760px]">
              <thead><tr className="border-b border-light-outline-variant">{['Visto em', 'Diques', 'Bombas', 'Fonte', 'Validade', 'Registrado por'].map((c) => <th key={c} className={TH}>{c}</th>)}</tr></thead>
              <tbody className="divide-y divide-light-surface-variant">
                {historico.map((r) => (
                  <tr key={r.id}>
                    <td className={`${TD} whitespace-nowrap`}>{fmtDataHora(r.registrado_em)}</td>
                    <td className={TD}>{NOME[r.diques]} {r.simulado && <Selo className="bg-risk-attention-container text-on-risk-attention-container">Exercício</Selo>}</td>
                    <td className={TD}>{pct(r.bombas_fracao)}</td>
                    <td className={TD}>{r.fonte}{r.observacoes && <span className="block text-label-md text-light-on-surface-variant">{r.observacoes}</span>}</td>
                    <td className={TD}>{r.validade_h} h</td>
                    <td className={TD}>{r.agente_nome}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}
      </Carga>
    </>
  );
}
