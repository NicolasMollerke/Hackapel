import { useState } from 'react';

import { Abas } from '../components/Abas';
import { CLASSE_CARTAO } from '../components/Cartao';
import { Cabecalho, Campo, Carga, Recado, Selo } from '../components/ui';
import { useCarregar } from '../hooks/useCarregar';
import { selecionar } from '../hooks/useSelecao';
import { NOME_REFERENCIA } from '../lib/cenarios';
import { formatoAntigo } from '../lib/ajuste';
import { baixarCsv } from '../lib/csv';
import { BOTAO, CAMPO, TD, TH } from '../lib/estilos';
import { detalhesDoEvento, nomeDaAcao } from '../lib/eventos';
import { fmtDataHora, fmtMetros } from '../lib/formato';
import { getRodadas } from '../services/central';
import { getAuditoria, type Evento } from '../services/operacoes';

const ABAS = { eventos: 'Decisões e mudanças', rodadas: 'Rodadas do modelo' };
const ENTIDADES: Record<string, string> = {
  previsao: 'Previsões', publicacao: 'Mapa público', alerta: 'Avisos', protecao: 'Diques e bombas', leitura: 'Régua', ocorrencia: 'Ocorrências', abrigo: 'Abrigos',
  item_estoque: 'Estoque', voluntario: 'Voluntários', transporte: 'Transportes', agente: 'Agentes', configuracao: 'Configurações', aprendizado: 'Modelo', execucao: 'Rodadas',
};
const PAGINA = 200;

export function HistoricoGeral() {
  const [aba, setAba] = useState<keyof typeof ABAS>('eventos');
  return (
    <>
      <Cabecalho titulo="Histórico" texto="Quem decidiu o quê e quando. Os registros só são acrescentados; a limpeza de 30 dias não apaga nenhum deles." />
      <Abas abas={ABAS} atual={aba} onMudar={setAba} rotulo="Seções do histórico" />
      {aba === 'eventos' ? <Eventos /> : <Rodadas />}
    </>
  );
}

function Eventos() {
  const [entidade, setEntidade] = useState('');
  const [desde, setDesde] = useState('');
  const [ate, setAte] = useState('');
  const [anteriores, setAnteriores] = useState<Evento[]>([]);
  const filtro = { entidade, desde: desde && new Date(`${desde}T00:00`).toISOString(), ate: ate && new Date(`${ate}T23:59:59`).toISOString() };
  const carga = useCarregar(() => getAuditoria({ ...filtro, limite: PAGINA }), [entidade, desde, ate]);
  const eventos = [...(carga.dados ?? []), ...anteriores];
  const [fim, setFim] = useState(false);
  const trocar = (mudar: (v: string) => void) => (e: { target: { value: string } }) => {
    mudar(e.target.value);
    setAnteriores([]);
    setFim(false);
  };
  const maisAntigos = async () => {
    const mais = await getAuditoria({ ...filtro, limite: PAGINA, antes_de: eventos[eventos.length - 1].id });
    setAnteriores((a) => [...a, ...mais]);
    setFim(mais.length < PAGINA);
  };
  return (
    <>
      <section className="grid sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md items-end">
        <Campo rotulo="Assunto"><select value={entidade} onChange={trocar(setEntidade)} className={CAMPO}><option value="">Todos</option>{Object.entries(ENTIDADES).map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select></Campo>
        <Campo rotulo="De"><input type="date" value={desde} onChange={trocar(setDesde)} className={CAMPO} /></Campo>
        <Campo rotulo="Até"><input type="date" value={ate} onChange={trocar(setAte)} className={CAMPO} /></Campo>
        <button type="button" className={BOTAO.secundario} onClick={() => baixarCsv('historico', ['id', 'quando', 'agente', 'acao', 'assunto', 'item', 'detalhes'], eventos.map((e) => [e.id, e.quando, e.agente_nome, nomeDaAcao(e.acao), ENTIDADES[e.entidade] ?? e.entidade, e.entidade_id, detalhesDoEvento(e)]))}>Baixar CSV</button>
      </section>
      <Carga carga={carga} altura="h-96">
        <section className={`${CLASSE_CARTAO} overflow-x-auto`}>
          <table className="w-full border-collapse min-w-[760px]">
            <thead><tr className="border-b border-light-outline-variant">{['Quando', 'Quem', 'O quê', 'Detalhes'].map((c) => <th key={c} className={TH}>{c}</th>)}</tr></thead>
            <tbody className="divide-y divide-light-surface-variant">
              {eventos.map((e) => (
                <tr key={e.id}>
                  <td className={`${TD} whitespace-nowrap`}>{fmtDataHora(e.quando)}</td>
                  <td className={TD}>{e.agente_nome}</td>
                  <td className={TD}>{nomeDaAcao(e.acao)}<span className="block text-label-md text-light-on-surface-variant">{ENTIDADES[e.entidade] ?? e.entidade}{e.entidade_id && ` #${e.entidade_id}`}</span></td>
                  <td className={`${TD} break-words max-w-xl`}>{detalhesDoEvento(e) || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {eventos.length === 0 && <p className="font-body text-body-md py-gutter-md">Nenhum registro com estes filtros.</p>}
        </section>
        {(carga.dados?.length ?? 0) === PAGINA && !fim && <button type="button" className={`${BOTAO.secundario} self-start`} onClick={() => void maisAntigos()}>Carregar mais antigos</button>}
      </Carga>
    </>
  );
}

function Rodadas() {
  const [resultado, setResultado] = useState('');
  const [todas, setTodas] = useState(false);
  const carga = useCarregar(() => getRodadas(todas), [todas]);
  const lista = (carga.dados ?? []).filter((r) => !resultado || r.status === resultado);
  const abrir = (id: number, tela: string) => {
    window.location.hash = tela;
    selecionar({ rodada: id });
  };
  return (
    <>
      <section className="flex flex-wrap gap-gutter-md items-end">
        <Campo rotulo="Resultado"><select value={resultado} onChange={(e) => setResultado(e.target.value)} className={CAMPO}><option value="">Todos</option><option value="sucesso">Com sucesso</option><option value="erro">Com erro</option></select></Campo>
        <label className="inline-flex items-center gap-gutter-sm min-h-11 font-body text-body-md"><input type="checkbox" checked={todas} onChange={(e) => setTodas(e.target.checked)} className="w-4 h-4" />Incluir outras versões do modelo</label>
        <button type="button" className={BOTAO.secundario} onClick={() => baixarCsv('rodadas', ['id', 'iniciada_em', 'status', 'versao', 'regua_m', 'regua', 'fonte', 'etapa_erro', 'mensagem'], lista.map((r) => [r.id, r.iniciada_em, r.status, r.versao_modelo, Number(r.regua_m), r.referencia, r.fonte_regua, r.etapa_erro, r.mensagem]))}>Baixar CSV</button>
      </section>
      <Carga carga={carga} altura="h-96">
        <section className={`${CLASSE_CARTAO} overflow-x-auto`}>
          <table className="w-full border-collapse min-w-[760px]">
            <thead><tr className="border-b border-light-outline-variant">{['Início', 'Resultado', 'Régua usada', 'Modelo', 'Abrir'].map((c) => <th key={c} className={TH}>{c}</th>)}</tr></thead>
            <tbody className="divide-y divide-light-surface-variant">
              {lista.map((r) => (
                <tr key={r.id}>
                  <td className={`${TD} whitespace-nowrap`}>{fmtDataHora(r.iniciada_em)}</td>
                  <td className={TD}>
                    <Selo className={r.status === 'erro' ? 'bg-risk-evacuate-container text-on-risk-evacuate-container' : 'bg-risk-normal-container text-on-risk-normal-container'}>{r.status === 'erro' ? `Erro${r.etapa_erro ? ` em ${r.etapa_erro}` : ''}` : 'Sucesso'}</Selo>
                    {formatoAntigo(r) && <span className="block text-label-md text-light-on-surface-variant pt-gutter-xs">Formato antigo: só A e D, sem ajuste</span>}
                    {r.status === 'erro' && <span className="block text-label-md">{r.mensagem}</span>}
                  </td>
                  <td className={TD}>{r.regua_m ? `${fmtMetros(r.regua_m)}${r.referencia ? ` (${NOME_REFERENCIA[r.referencia]})` : ''}` : '—'}</td>
                  <td className={TD}>{r.versao_modelo ?? '—'}</td>
                  <td className={TD}>
                    {r.status === 'sucesso' && (r.limpa_em ? 'Só o resumo: os mapas foram limpos' : (
                      <div className="flex gap-gutter-xs">
                        <button type="button" className={BOTAO.secundario} onClick={() => abrir(r.id, 'mapa-de-risco')}>Mapa</button>
                        <button type="button" className={BOTAO.secundario} onClick={() => abrir(r.id, 'validar-previsoes')}>Previsões</button>
                      </div>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        <Recado>Rodadas antigas abrem como foram emitidas. Para publicar um mapa delas é preciso confirmar que são antigas.</Recado>
      </Carga>
    </>
  );
}
