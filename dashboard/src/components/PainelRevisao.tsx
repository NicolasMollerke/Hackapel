import { useEffect, useState, type FormEvent, type ReactNode } from 'react';

import { useCarregar } from '../hooks/useCarregar';
import { fmtFaixa, fmtInteiro, fmtMetros, fmtNivel, numero, rotuloHorizonte } from '../lib/formato';
import {
  acaoPorProfundidade,
  CLASSE_ACAO,
  CLASSE_STATUS,
  COR_ACAO,
  NOME_ACAO,
  NOME_CENARIO,
  NOME_STATUS,
} from '../lib/risco';
import {
  ErroApi,
  getAreasPrevisao,
  getImpactosBairro,
  getPrevisao,
  revisarPrevisao,
  type Acao,
  type Cenario,
  type Decisao,
  type HorizonteResumo,
  type RevisaoEntrada,
} from '../services/api';
import { FloodMap } from './FloodMap';

type Props = {
  horizonte: HorizonteResumo;
  cenarioInicial?: Cenario;
  onFechar: () => void;
  onRevisada: () => void;
};

const CENARIOS: Cenario[] = ['resiste', 'falha'];
const ACOES: Acao[] = ['evacuar', 'preparar_saida', 'atencao'];
const CHAVE_REVISOR = 'painel-mare:revisor';

const ROTULO_DECISAO: Record<Decisao, string> = {
  aprovar: 'Aprovar e publicar',
  ajustar: 'Ajustar',
  rejeitar: 'Rejeitar',
};

const CLASSE_ROTULO = 'font-headline text-label-sm text-light-on-surface-variant';
const CLASSE_CAMPO =
  'min-h-10 w-full rounded border border-light-outline bg-light-surface-container-lowest px-gutter-md py-gutter-xs font-body text-body-md text-light-on-surface';

function carregarPrevisao(id: number) {
  return Promise.all([getPrevisao(id), getAreasPrevisao(id), getImpactosBairro(id)]);
}

function Secao({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-gutter-sm">
      <h3 className="font-headline text-title-md text-light-on-surface">{titulo}</h3>
      {children}
    </section>
  );
}

/** Painel lateral: mancha, faixa, domicílios, bairros e dados de entrada de UMA previsão, e a decisão. */
export function PainelRevisao({ horizonte, cenarioInicial = 'resiste', onFechar, onRevisada }: Props) {
  const [cenario, setCenario] = useState<Cenario>(cenarioInicial);
  const curta = horizonte.previsoes[cenario];
  const id = curta?.id ?? null;
  const carga = useCarregar(() => (id === null ? Promise.resolve(null) : carregarPrevisao(id)), [id, curta?.status ?? null]);
  const [previsao, areas, bairros] = carga.dados ?? [null, null, null];

  const [decisao, setDecisao] = useState<Decisao | null>(null);
  const [justificativa, setJustificativa] = useState('');
  const [revisor, setRevisor] = useState(() => localStorage.getItem(CHAVE_REVISOR) ?? '');
  const [nivelAjustado, setNivelAjustado] = useState('');
  const [cenarioAjustado, setCenarioAjustado] = useState<Cenario | ''>('');
  const [enviando, setEnviando] = useState(false);
  const [erroEnvio, setErroEnvio] = useState<string | null>(null);
  const [concluida, setConcluida] = useState<string | null>(null);

  useEffect(() => {
    const tecla = (e: KeyboardEvent) => e.key === 'Escape' && onFechar();
    window.addEventListener('keydown', tecla);
    return () => window.removeEventListener('keydown', tecla);
  }, [onFechar]);

  const trocarCenario = (c: Cenario) => {
    setCenario(c);
    setDecisao(null);
    setErroEnvio(null);
    setConcluida(null);
  };

  const status = previsao?.status ?? curta?.status ?? null;
  const pendente = status === 'pendente';

  const enviar = async (e: FormEvent) => {
    e.preventDefault();
    if (!decisao || id === null) return;
    const nivel = nivelAjustado.trim() === '' ? null : Number(nivelAjustado.replace(',', '.'));
    if (justificativa.trim().length < 3) return setErroEnvio('Escreva a justificativa (pelo menos 3 letras).');
    if (revisor.trim().length < 2) return setErroEnvio('Informe o nome de quem revisou.');
    if (decisao === 'ajustar') {
      if (nivel === null && cenarioAjustado === '') return setErroEnvio('Para ajustar, informe o nível e/ou o cenário.');
      if (nivel !== null && !(nivel > 0 && nivel < 10 && Math.abs(Math.round(nivel * 100) - nivel * 100) < 1e-6)) {
        return setErroEnvio('Nível ajustado: um número entre 0 e 10 m, com até 2 casas decimais.');
      }
    }
    const entrada: RevisaoEntrada = { decisao, justificativa: justificativa.trim(), revisor_nome: revisor.trim() };
    if (decisao === 'ajustar') {
      if (nivel !== null) entrada.nivel_ajustado_m = nivel;
      if (cenarioAjustado !== '') entrada.cenario_dique = cenarioAjustado;
    }
    setEnviando(true);
    setErroEnvio(null);
    try {
      const saida = await revisarPrevisao(id, entrada);
      localStorage.setItem(CHAVE_REVISOR, entrada.revisor_nome);
      setConcluida(`${ROTULO_DECISAO[saida.decisao]}: previsão ${NOME_STATUS[saida.status_previsao].toLowerCase()}.`);
      setDecisao(null);
      setJustificativa('');
      setNivelAjustado('');
      setCenarioAjustado('');
      onRevisada();
    } catch (erro) {
      setErroEnvio(erro instanceof ErroApi ? erro.message : String(erro));
    } finally {
      setEnviando(false);
    }
  };

  const entradas = previsao?.entradas;
  const saturacao = entradas?.saturacao_chuva;

  return (
    <div className="fixed inset-0 z-40 flex justify-end">
      <button type="button" aria-label="Fechar" onClick={onFechar} className="absolute inset-0 bg-light-inverse-surface/40" />
      <aside
        role="dialog"
        aria-modal="true"
        aria-label={`Revisar previsão de ${rotuloHorizonte(horizonte.horizonte_dias)}`}
        className="relative h-full w-full max-w-[760px] bg-light-surface-container-lowest border-l border-light-outline-variant shadow-xl overflow-y-auto flex flex-col"
      >
        <header className="sticky top-0 z-10 bg-light-surface-container-lowest border-b border-light-outline-variant px-gutter-xl py-gutter-md flex items-center justify-between gap-gutter-md">
          <div className="flex flex-col gap-gutter-xs">
            <h2 className="font-headline text-headline-md text-light-on-surface">
              Revisar previsão · {rotuloHorizonte(horizonte.horizonte_dias)}
            </h2>
            <span className="font-mono text-mono-md text-light-on-surface-variant tabular-nums">
              {previsao ? `Previsão #${previsao.id}` : '—'}
              {status && (
                <span className={`ml-gutter-sm px-gutter-sm py-gutter-xs rounded-full font-headline text-label-sm ${CLASSE_STATUS[status]}`}>
                  {NOME_STATUS[status]}
                </span>
              )}
            </span>
          </div>
          <button
            type="button"
            onClick={onFechar}
            className="min-h-10 px-gutter-md rounded border border-light-outline bg-light-surface-container-lowest text-light-primary hover:bg-light-surface-container-low inline-flex items-center gap-gutter-xs"
          >
            <span className="material-symbols-outlined text-label-lg" aria-hidden="true">
              close
            </span>
            <span className="font-headline text-label-md">Fechar</span>
          </button>
        </header>

        <div className="p-gutter-xl flex flex-col gap-gutter-xl">
          <div className="flex items-center justify-between gap-gutter-md">
            <span className="font-headline text-label-md text-light-on-surface-variant">Cenário:</span>
            <div
              role="group"
              aria-label="Selecionar cenário do dique"
              className="inline-flex rounded border border-light-outline p-gutter-xs bg-light-surface-container-low gap-gutter-xs"
            >
              {CENARIOS.map((c) => (
                <button
                  key={c}
                  type="button"
                  aria-pressed={cenario === c}
                  onClick={() => trocarCenario(c)}
                  className={
                    cenario === c
                      ? 'min-h-10 px-gutter-md rounded bg-light-primary text-light-on-primary font-headline text-label-md'
                      : 'min-h-10 px-gutter-md rounded text-light-on-surface font-headline text-label-md hover:bg-light-surface-container'
                  }
                >
                  {NOME_CENARIO[c]}
                </button>
              ))}
            </div>
          </div>

          {id === null && (
            <p className="font-body text-body-md text-light-on-surface-variant">Não há previsão deste cenário nesta rodada.</p>
          )}
          {carga.erro && (
            <p className="font-body text-body-md text-light-error">Não foi possível carregar a previsão: {carga.erro.message}</p>
          )}

          <div className="relative h-80 rounded-md overflow-hidden border border-light-outline-variant">
            <FloodMap areas={areas} />
            <div className="absolute left-gutter-sm top-gutter-sm rounded bg-light-surface-container-lowest/95 border border-light-outline-variant px-gutter-sm py-gutter-xs flex flex-col gap-gutter-xs">
              {ACOES.map((a) => (
                <span key={a} className="inline-flex items-center gap-gutter-xs font-headline text-label-sm text-light-on-surface">
                  <span className="w-3 h-3 rounded-sm" style={{ background: COR_ACAO[a] }} aria-hidden="true" />
                  {NOME_ACAO[a]}
                </span>
              ))}
            </div>
            {carga.carregando && (
              <div className="absolute inset-0 bg-light-surface-container-low/60 animate-pulse" aria-label="Carregando a mancha" />
            )}
            {!carga.carregando && areas && areas.features.length === 0 && (
              <span className="absolute bottom-gutter-sm right-gutter-sm rounded bg-light-surface-container-lowest px-gutter-sm py-gutter-xs font-body text-label-sm">
                Sem área alagada neste nível.
              </span>
            )}
          </div>

          <div className="grid grid-cols-2 gap-gutter-lg">
            <Secao titulo="Faixa de nível">
              <div className="flex items-end justify-between gap-gutter-xs">
                <div className="flex flex-col">
                  <span className={CLASSE_ROTULO}>mín</span>
                  <span className="font-mono text-title-lg text-light-on-surface tabular-nums">{fmtNivel(horizonte.nivel_min_m)}</span>
                </div>
                <div className="flex flex-col">
                  <span className="font-headline text-label-sm text-light-primary">central</span>
                  <span className="font-mono text-title-lg text-light-primary tabular-nums">{fmtNivel(horizonte.nivel_central_m)}</span>
                </div>
                <div className="flex flex-col">
                  <span className="font-headline text-label-sm text-risk-prepare">máx</span>
                  <span className="font-mono text-title-lg text-risk-prepare tabular-nums">{fmtMetros(horizonte.nivel_max_m)}</span>
                </div>
              </div>
            </Secao>
            <Secao titulo="Domicílios atingidos">
              <div className="grid grid-cols-2 gap-gutter-md">
                {CENARIOS.map((c) => (
                  <div key={c} className="flex flex-col">
                    <span className={c === 'falha' ? 'font-headline text-label-sm text-risk-prepare' : CLASSE_ROTULO}>
                      {NOME_CENARIO[c]}
                    </span>
                    <span className={`font-mono text-headline-md tabular-nums ${c === 'falha' ? 'text-risk-prepare' : 'text-light-on-surface'}`}>
                      {fmtInteiro(horizonte.domicilios_central[c])}
                    </span>
                    <span className="font-mono text-label-sm text-light-on-surface-variant tabular-nums">
                      faixa {fmtFaixa(horizonte.domicilios_faixa[c].min, horizonte.domicilios_faixa[c].max)}
                    </span>
                  </div>
                ))}
              </div>
            </Secao>
          </div>

          <Secao titulo={`Bairros atingidos · ${NOME_CENARIO[cenario]}`}>
            {bairros && bairros.length === 0 && (
              <span className="font-body text-body-md text-light-on-surface-variant">Nenhum bairro atingido.</span>
            )}
            {bairros && bairros.length > 0 && (
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-light-outline-variant text-light-on-surface-variant">
                    <th className="py-gutter-xs pr-gutter-md font-headline text-label-sm">Bairro</th>
                    <th className="py-gutter-xs px-gutter-md font-headline text-label-sm">Domicílios</th>
                    <th className="py-gutter-xs px-gutter-md font-headline text-label-sm">Prof. média</th>
                    <th className="py-gutter-xs pl-gutter-md font-headline text-label-sm">Ação</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-light-surface-variant">
                  {bairros.map((b) => {
                    const prof = numero(b.prof_media_m);
                    const acao = prof === null ? null : acaoPorProfundidade(prof);
                    return (
                      <tr key={b.bairro}>
                        <td className="py-gutter-xs pr-gutter-md font-headline text-label-md text-light-on-surface">{b.bairro}</td>
                        <td className="py-gutter-xs px-gutter-md font-mono text-mono-md tabular-nums">{fmtInteiro(b.domicilios)}</td>
                        <td className="py-gutter-xs px-gutter-md font-mono text-mono-md tabular-nums">{fmtMetros(prof)}</td>
                        <td className="py-gutter-xs pl-gutter-md">
                          {acao && (
                            <span className={`px-gutter-sm py-gutter-xs rounded-full ${CLASSE_ACAO[acao]} font-headline text-label-sm whitespace-nowrap`}>
                              {NOME_ACAO[acao]}
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </Secao>

          <Secao titulo="Dados de entrada">
            <dl className="grid grid-cols-2 gap-x-gutter-lg gap-y-gutter-sm">
              <div className="flex flex-col">
                <dt className={CLASSE_ROTULO}>Régua</dt>
                <dd className="font-mono text-mono-md tabular-nums">{fmtMetros(entradas?.regua_m)}</dd>
              </div>
              <div className="flex flex-col">
                <dt className={CLASSE_ROTULO}>Fonte da régua</dt>
                <dd className="font-body text-body-md">{entradas?.fonte_regua ?? '—'}</dd>
              </div>
              <div className="flex flex-col">
                <dt className={CLASSE_ROTULO}>Versão do modelo</dt>
                <dd className="font-body text-body-md">{entradas?.versao_modelo ?? '—'}</dd>
              </div>
              <div className="flex flex-col">
                <dt className={CLASSE_ROTULO}>Nível da mancha</dt>
                <dd className="font-mono text-mono-md tabular-nums">{fmtMetros(entradas?.nivel_mancha_m)}</dd>
              </div>
              <div className="flex flex-col col-span-2">
                <dt className={CLASSE_ROTULO}>Saturação do solo (chuva acumulada)</dt>
                <dd className="font-mono text-mono-md tabular-nums">
                  {saturacao?.erro
                    ? `não calculada: ${saturacao.erro}`
                    : saturacao
                      ? `7 dias ${fmtInteiro(saturacao.chuva_7d_mm)} mm · 30 dias ${fmtInteiro(saturacao.chuva_30d_mm)} mm · 60 dias ${fmtInteiro(saturacao.chuva_60d_mm)} mm${saturacao.alerta ? ' · em alerta' : ''}`
                      : '—'}
                </dd>
              </div>
            </dl>
          </Secao>

          <Secao titulo="Decisão">
            {concluida && (
              <p role="status" className="rounded bg-risk-normal-container text-on-risk-normal-container px-gutter-md py-gutter-sm font-headline text-label-md">
                {concluida}
              </p>
            )}
            {status && !pendente && !concluida && (
              <p className="font-body text-body-md text-light-on-surface-variant">
                Esta previsão já foi revisada ({NOME_STATUS[status].toLowerCase()}). Cada previsão é revisada uma única vez.
              </p>
            )}
            {pendente && (
              <form onSubmit={enviar} className="flex flex-col gap-gutter-md">
                <div className="flex flex-wrap gap-gutter-sm">
                  {(['aprovar', 'ajustar', 'rejeitar'] as Decisao[]).map((d) => (
                    <button
                      key={d}
                      type="button"
                      aria-pressed={decisao === d}
                      onClick={() => setDecisao(d)}
                      className={
                        decisao === d
                          ? `min-h-10 px-gutter-md rounded font-headline text-label-md ${d === 'rejeitar' ? 'bg-risk-evacuate text-on-risk-evacuate' : 'bg-light-primary text-light-on-primary'}`
                          : 'min-h-10 px-gutter-md rounded border border-light-primary bg-light-surface-container-lowest text-light-primary font-headline text-label-md hover:bg-light-surface-container'
                      }
                    >
                      {ROTULO_DECISAO[d]}
                    </button>
                  ))}
                </div>

                {decisao && (
                  <>
                    <p className="font-body text-label-sm text-light-on-surface-variant">
                      A decisão vale só para esta previsão ({NOME_CENARIO[cenario].toLowerCase()},{' '}
                      {rotuloHorizonte(horizonte.horizonte_dias).toLowerCase()}). O outro cenário é revisado à parte.
                    </p>
                    {decisao === 'ajustar' && (
                      <div className="grid grid-cols-2 gap-gutter-md">
                        <label className="flex flex-col gap-gutter-xs">
                          <span className={CLASSE_ROTULO}>Nível ajustado (m)</span>
                          <input
                            type="number"
                            inputMode="decimal"
                            step="0.01"
                            min="0.01"
                            max="9.99"
                            value={nivelAjustado}
                            onChange={(e) => setNivelAjustado(e.target.value)}
                            placeholder={fmtNivel(horizonte.nivel_central_m)}
                            className={CLASSE_CAMPO}
                          />
                        </label>
                        <label className="flex flex-col gap-gutter-xs">
                          <span className={CLASSE_ROTULO}>Cenário do dique</span>
                          <select
                            value={cenarioAjustado}
                            onChange={(e) => setCenarioAjustado(e.target.value as Cenario | '')}
                            className={CLASSE_CAMPO}
                          >
                            <option value="">Manter</option>
                            {CENARIOS.map((c) => (
                              <option key={c} value={c}>
                                {NOME_CENARIO[c]}
                              </option>
                            ))}
                          </select>
                        </label>
                      </div>
                    )}
                    <label className="flex flex-col gap-gutter-xs">
                      <span className={CLASSE_ROTULO}>Justificativa (obrigatória)</span>
                      <textarea
                        required
                        rows={3}
                        value={justificativa}
                        onChange={(e) => setJustificativa(e.target.value)}
                        className={`${CLASSE_CAMPO} py-gutter-sm`}
                      />
                    </label>
                    <label className="flex flex-col gap-gutter-xs">
                      <span className={CLASSE_ROTULO}>Nome de quem revisou</span>
                      <input
                        required
                        value={revisor}
                        onChange={(e) => setRevisor(e.target.value)}
                        autoComplete="name"
                        className={CLASSE_CAMPO}
                      />
                    </label>
                    {erroEnvio && (
                      <p role="alert" className="font-body text-body-md text-light-error">
                        {erroEnvio}
                      </p>
                    )}
                    <div>
                      <button
                        type="submit"
                        disabled={enviando}
                        className="min-h-10 px-gutter-md py-gutter-xs bg-light-primary text-light-on-primary rounded font-headline text-label-md inline-flex items-center gap-gutter-xs hover:bg-light-primary-container disabled:opacity-60"
                      >
                        {enviando ? 'Enviando…' : `Confirmar: ${ROTULO_DECISAO[decisao]}`}
                      </button>
                    </div>
                  </>
                )}
              </form>
            )}
          </Secao>
        </div>
      </aside>
    </div>
  );
}
