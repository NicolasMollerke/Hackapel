import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';

import { useCarregar } from '../hooks/useCarregar';
import { motivoSemAjuste } from '../lib/ajuste';
import { CENARIOS_CALCULAVEIS, EXPLICACAO_CENARIO, NOME_REFERENCIA, rotuloCenario } from '../lib/cenarios';
import { BOTAO, CAMPO, NUM } from '../lib/estilos';
import { fmtDataHora, fmtFaixa, fmtInteiro, fmtMetros, fmtNivel } from '../lib/formato';
import { CLASSE_STATUS, COR_ACAO, NOME_ACAO, NOME_STATUS } from '../lib/risco';
import { nomePrazo, semJargao } from '../lib/situacao';
import { pode, useAgente } from '../lib/sessao';
import { ErroApi, getAreasPrevisao, getPrevisao, type Acao, type CodigoCenario, type Decisao } from '../services/api';
import {
  getCapacidades,
  getDetalhes,
  previaAjuste,
  revisarPrevisao,
  type Ajuste,
  type HorizonteRodada,
  type Impacto,
  type Diferencas as TipoDiferencas,
} from '../services/central';
import { TabelaDiferencas } from './Diferencas';
import { Mapa } from './Mapa';
import { Campo, Carga, Recado, Selo } from './ui';

const ACOES: Acao[] = ['evacuar', 'preparar_saida', 'atencao'];
const ROTULO_DECISAO: Record<Decisao, string> = { aprovar: 'Aprovar (ainda não publica)', ajustar: 'Ajustar', rejeitar: 'Rejeitar' };
const decimal = (texto: string) => (texto.trim() === '' ? undefined : Number(texto.replace(',', '.')));

function Dado({ rotulo, children, ajuda }: { rotulo: string; children: ReactNode; ajuda?: string }) {
  return (
    <div className="flex flex-col min-w-0" title={ajuda}>
      <dt className="font-headline text-label-sm text-light-on-surface-variant">{rotulo}</dt>
      <dd className={`${NUM} text-light-on-surface break-words`}>{children}</dd>
    </div>
  );
}

function Secao({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-gutter-sm">
      <h3 className="font-headline text-title-md text-light-on-surface">{titulo}</h3>
      {children}
    </section>
  );
}

type Previa = { chave: string; ajustada: Impacto; diferencas: TipoDiferencas };
type Props = { previsaoId: number; horizonte: HorizonteRodada; onFechar: () => void; onRevisada: () => void };

/** Uma previsão por inteiro e a decisão sobre ela. Aprovar aqui não publica nada. */
export function PainelPrevisao({ previsaoId, horizonte, onFechar, onRevisada }: Props) {
  const agente = useAgente();
  const [versao, setVersao] = useState(0);
  const carga = useCarregar(
    () => Promise.all([getPrevisao(previsaoId), getAreasPrevisao(previsaoId), getDetalhes(previsaoId)]),
    [previsaoId, versao],
  );
  const [previsao, areas, detalhes] = carga.dados ?? [null, null, null];

  // Sem resposta, o botão continua ativo: a API ainda confere e explica.
  const { dados: capacidades } = useCarregar(getCapacidades, []);

  const [decisao, setDecisao] = useState<Decisao | null>(null);
  const [justificativa, setJustificativa] = useState('');
  const [nivel, setNivel] = useState('');
  const [cenario, setCenario] = useState<CodigoCenario | ''>('');
  const [chuva, setChuva] = useState('');
  const [bombas, setBombas] = useState('');
  const [previa, setPrevia] = useState<Previa | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [feito, setFeito] = useState<string | null>(null);

  const fecharRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const anterior = document.activeElement as HTMLElement | null;
    fecharRef.current?.focus();
    return () => anterior?.focus();
  }, []);
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => e.key === 'Escape' && onFechar();
    window.addEventListener('keydown', tecla);
    return () => window.removeEventListener('keydown', tecla);
  }, [onFechar]);

  const ajuste = (): Ajuste => {
    const pct = decimal(bombas);
    return {
      nivel_ajustado_m: decimal(nivel),
      cenario: cenario || undefined,
      chuva_mm: decimal(chuva),
      bombas: pct === undefined ? undefined : pct / 100,
    };
  };
  const chave = JSON.stringify(ajuste());
  const previaAtual = previa?.chave === chave ? previa : null; // mudou um campo: precisa recalcular

  const tentar = async (acao: () => Promise<void>) => {
    setOcupado(true);
    setErro(null);
    try {
      await acao();
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.message : String(falha));
    } finally {
      setOcupado(false);
    }
  };
  const recalcular = () =>
    tentar(async () => {
      const { ajustada, diferencas } = await previaAjuste(previsaoId, ajuste());
      setPrevia({ chave, ajustada, diferencas });
    });
  const confirmar = (e: FormEvent) => {
    e.preventDefault();
    if (!decisao) return;
    void tentar(async () => {
      const saida = await revisarPrevisao(previsaoId, {
        decisao,
        justificativa: justificativa.trim(),
        ...(decisao === 'ajustar' ? ajuste() : {}),
      });
      setFeito(
        saida.previsao_derivada_id
          ? `Ajuste registrado. A versão recalculada é a previsão #${saida.previsao_derivada_id}, já aprovada; a original foi preservada.`
          : `Previsão ${NOME_STATUS[saida.status_previsao].toLowerCase()}.`,
      );
      setDecisao(null);
      setVersao((v) => v + 1);
      onRevisada();
    });
  };

  const g = previsao?.cenario === 'G';
  const semAjuste = previsao ? motivoSemAjuste(previsao, capacidades) : null;
  const saturacao = previsao?.entradas.saturacao_chuva;
  const titulo = previsao ? `${nomePrazo(previsao.horizonte_horas)} · ${rotuloCenario(previsao.cenario)}` : 'Previsão';

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div aria-hidden="true" onClick={onFechar} className="absolute inset-0 bg-light-inverse-surface/40" />
      <aside role="dialog" aria-modal="true" aria-label={`Revisar previsão ${titulo}`} className="relative h-full w-full max-w-[800px] bg-light-surface-container-lowest border-l border-light-outline-variant overflow-y-auto">
        <header className="sticky top-0 z-10 bg-light-surface-container-lowest border-b border-light-outline-variant px-gutter-lg lg:px-gutter-xl py-gutter-md flex items-start justify-between gap-gutter-md">
          <div className="flex flex-col gap-gutter-xs">
            <h2 className="font-headline text-headline-md text-light-on-surface">{titulo}</h2>
            {previsao && (
              <span className="flex flex-wrap items-center gap-gutter-sm">
                <span className={NUM}>Previsão #{previsao.id}</span>
                <Selo className={CLASSE_STATUS[previsao.status]}>{NOME_STATUS[previsao.status]}</Selo>
                {previsao.previsao_origem_id && <span className="font-body text-label-md">ajuste da previsão #{previsao.previsao_origem_id}</span>}
              </span>
            )}
          </div>
          <button ref={fecharRef} type="button" onClick={onFechar} className={BOTAO.secundario}>
            <span className="material-symbols-outlined text-label-lg" aria-hidden="true">close</span>
            Fechar
          </button>
        </header>

        <div className="p-gutter-lg lg:p-gutter-xl flex flex-col gap-gutter-xl">
          {feito && (
            <Recado tom="ok">
              {feito} A população ainda não vê nada: o próximo passo é <a className="underline" href="#mapa-publico">publicar o mapa</a> ou{' '}
              <a className="underline" href="#avisos-publicados">preparar um aviso</a>.
            </Recado>
          )}
          <Carga carga={carga}>
            {previsao && detalhes && (
              <>
                {previsao.cenario && <p className="font-body text-body-md text-light-on-surface-variant">{EXPLICACAO_CENARIO[previsao.cenario]}</p>}
                {horizonte.confiabilidade && <Recado tom={previsao.horizonte_horas >= 72 ? 'atencao' : 'info'}>Confiança neste prazo: {semJargao(horizonte.confiabilidade)}.</Recado>}

                {!g && (
                  <div className="flex flex-col gap-gutter-xs">
                    <div className="relative h-80 rounded-md overflow-hidden border border-light-outline-variant">
                      <Mapa areas={previaAtual?.ajustada.areas ?? areas} />
                    </div>
                    <div className="flex flex-wrap gap-gutter-md font-body text-label-md text-light-on-surface-variant">
                      {ACOES.map((a) => (
                        <span key={a} className="inline-flex items-center gap-gutter-xs">
                          <span className="w-3 h-3 rounded-sm" style={{ background: COR_ACAO[a] }} aria-hidden="true" />
                          {NOME_ACAO[a]}
                        </span>
                      ))}
                      <span>
                        {previaAtual
                          ? `Mancha do ajuste, no nível de ${fmtMetros(previaAtual.ajustada.parametros.nivel_mm / 1000)}`
                          : `Mancha no nível ${previsao.tipo_impacto === 'condicional' ? 'fixado' : 'provável'} de ${fmtMetros(previsao.nivel_canal_m)}`}
                        {!previaAtual && areas?.features.length === 0 ? ': nenhuma área alagada' : ''}
                      </span>
                    </div>
                  </div>
                )}

                <dl className="grid grid-cols-2 md:grid-cols-4 gap-gutter-md">
                  <Dado rotulo="Faixa do nível (P05–P95)">
                    {previsao.nivel_min_m === null ? 'sem faixa (nível fixo)' : `${fmtNivel(previsao.nivel_min_m)} – ${fmtMetros(previsao.nivel_max_m)}`}
                  </Dado>
                  <Dado rotulo={previsao.tipo_impacto === 'condicional' ? 'Nível fixado' : 'Nível provável (P50)'}>{fmtMetros(previsao.nivel_canal_m)}</Dado>
                  <Dado rotulo="Faixa de casas (P05–P95)">{fmtFaixa(previsao.domicilios_p05, previsao.domicilios_p95)}</Dado>
                  <Dado rotulo={previsao.tipo_impacto === 'condicional' ? 'Casas neste nível' : 'Casas: valor provável / média'}>
                    {g ? 'não se aplica a G' : `${fmtInteiro(previsao.domicilios_atingidos)}${previsao.domicilios_esperado === null ? '' : ` / ${fmtInteiro(previsao.domicilios_esperado)}`}`}
                  </Dado>
                  <Dado rotulo="Chance de passar a cota de atenção">
                    {horizonte.prob_atencao === null ? '—' : `${fmtInteiro(horizonte.prob_atencao * 100)}%`}
                  </Dado>
                  <Dado rotulo="Chuva prevista em 24 h">{horizonte.chuva_24h_mm === null ? '—' : `${fmtInteiro(horizonte.chuva_24h_mm)} mm`}</Dado>
                  <Dado rotulo="Vale para">{fmtDataHora(previsao.alvo_em)}</Dado>
                  <Dado rotulo="Emitida em">{fmtDataHora(previsao.emitida_em)}</Dado>
                </dl>

                <div className="grid md:grid-cols-2 gap-gutter-lg">
                  <Secao titulo="Microrregiões mais atingidas (média)">
                    {detalhes.microrregioes.length === 0 ? (
                      <p className="font-body text-body-md text-light-on-surface-variant">{g ? 'G não tem divisão por microrregião.' : 'Nenhuma.'}</p>
                    ) : (
                      <ul className="divide-y divide-light-surface-variant">
                        {detalhes.microrregioes.slice(0, 8).map((m) => (
                          <li key={m.codigo} className="py-gutter-xs flex justify-between gap-gutter-md font-body text-body-md">
                            <span>{m.nome}</span>
                            <span className={NUM}>{fmtInteiro(m.domicilios)}</span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </Secao>
                  <Secao titulo="Infraestrutura com 50% ou mais de chance">
                    {detalhes.infraestrutura.length === 0 ? (
                      <p className="font-body text-body-md text-light-on-surface-variant">Nenhum ponto neste nível.</p>
                    ) : (
                      <ul className="divide-y divide-light-surface-variant">
                        {detalhes.infraestrutura.slice(0, 8).map((i) => (
                          <li key={`${i.nome}${i.lon}`} className="py-gutter-xs flex justify-between gap-gutter-md font-body text-body-md">
                            <span>{i.nome} ({i.tipo})</span>
                            <span className={NUM}>{fmtInteiro(i.prob * 100)}%</span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </Secao>
                </div>

                <Secao titulo="De onde vieram os dados">
                  <dl className="grid grid-cols-2 md:grid-cols-3 gap-gutter-md">
                    <Dado rotulo="Régua usada">
                      {fmtMetros(previsao.entradas.regua_m)} {previsao.referencia ? `(${NOME_REFERENCIA[previsao.referencia]})` : ''}
                    </Dado>
                    <Dado rotulo="Fonte">{previsao.entradas.fonte_regua ?? '—'}</Dado>
                    <Dado rotulo="Modelo">{previsao.entradas.versao_modelo ?? '—'}</Dado>
                    <Dado rotulo="Chuva acumulada 7 / 30 / 60 dias (v1)">
                      {saturacao && !saturacao.erro ? `${fmtInteiro(saturacao.chuva_7d_mm)} / ${fmtInteiro(saturacao.chuva_30d_mm)} / ${fmtInteiro(saturacao.chuva_60d_mm)} mm` : 'não calculada'}
                    </Dado>
                    {previsao.entradas.ajuste && <Dado rotulo="Ajustada por">{previsao.entradas.ajuste.por}: {previsao.entradas.ajuste.motivo}</Dado>}
                  </dl>
                  {detalhes.nota && <p className="font-body text-label-md text-light-on-surface-variant">{detalhes.nota}</p>}
                </Secao>

                <Secao titulo="Decisão">
                  {g ? (
                    <Recado>G é a faixa entre A e D e não se revisa. Decida sobre A, D ou outro cenário.</Recado>
                  ) : previsao.status !== 'pendente' ? (
                    <p className="font-body text-body-md text-light-on-surface-variant">
                      Esta previsão já foi revisada ({NOME_STATUS[previsao.status].toLowerCase()}). Cada previsão é revisada uma única vez.
                    </p>
                  ) : !pode(agente, 'revisao') ? (
                    <Recado>Seu perfil só consulta. Para decidir, entre com um perfil de revisão.</Recado>
                  ) : (
                    <form onSubmit={confirmar} className="flex flex-col gap-gutter-md">
                      <div className="flex flex-wrap gap-gutter-sm">
                        {(['aprovar', 'ajustar', 'rejeitar'] as Decisao[]).map((d) => (
                          <button key={d} type="button" aria-pressed={decisao === d} disabled={d === 'ajustar' && semAjuste !== null} aria-describedby={d === 'ajustar' && semAjuste ? 'motivo-sem-ajuste' : undefined} onClick={() => { setDecisao(d); setErro(null); }} className={decisao !== d ? BOTAO.secundario : d === 'rejeitar' ? BOTAO.perigo : BOTAO.primario}>
                            {ROTULO_DECISAO[d]}
                          </button>
                        ))}
                      </div>
                      {semAjuste && <p id="motivo-sem-ajuste" className="font-body text-body-md text-light-on-surface">Ajustar não está disponível. {semAjuste}.</p>}
                      {decisao && (
                        <p className="font-body text-label-md text-light-on-surface-variant">
                          Vale só para esta previsão. {decisao !== 'rejeitar' && 'Nada aparece no app até alguém publicar.'}
                        </p>
                      )}
                      {decisao === 'ajustar' && (
                        <>
                          <div className="grid grid-cols-2 md:grid-cols-4 gap-gutter-md items-end">
                            <Campo rotulo="Nível (m)">
                              <input type="number" step="0.001" min="-0.99" max="4.99" value={nivel} placeholder={fmtNivel(previsao.nivel_canal_m)} onChange={(e) => setNivel(e.target.value)} className={CAMPO} />
                            </Campo>
                            <Campo rotulo="Cenário">
                              <select value={cenario} onChange={(e) => setCenario(e.target.value as CodigoCenario | '')} className={CAMPO}>
                                <option value="">Manter</option>
                                {CENARIOS_CALCULAVEIS.map((c) => <option key={c} value={c}>{rotuloCenario(c)}</option>)}
                              </select>
                            </Campo>
                            <Campo rotulo="Chuva 24 h (mm)">
                              <input type="number" step="0.1" min="0" max="500" value={chuva} placeholder="Manter" onChange={(e) => setChuva(e.target.value)} className={CAMPO} />
                            </Campo>
                            <Campo rotulo="Bombas (%)">
                              <input type="number" step="1" min="0" max="100" value={bombas} placeholder="Manter" onChange={(e) => setBombas(e.target.value)} className={CAMPO} />
                            </Campo>
                          </div>
                          <p className="font-body text-label-md text-light-on-surface-variant">
                            Nos cenários A a D a chuva só entra na conta se a capacidade das bombas for informada.
                          </p>
                          <button type="button" onClick={recalcular} disabled={ocupado || chave === '{}'} className={`${BOTAO.secundario} self-start`}>
                            {ocupado ? 'Calculando…' : 'Recalcular antes de confirmar'}
                          </button>
                          {previaAtual && (
                            <>
                              <TabelaDiferencas d={previaAtual.diferencas} antes="Original" depois="Ajustada" />
                              <p className="font-body text-label-md text-light-on-surface-variant">
                                Os dois lados são o impacto em um nível fixo (a original no nível provável), por isso podem diferir do valor da rodada.
                              </p>
                            </>
                          )}
                        </>
                      )}
                      {decisao && (
                        <>
                          <Campo rotulo="Justificativa">
                            <textarea required minLength={3} rows={3} value={justificativa} onChange={(e) => setJustificativa(e.target.value)} className={CAMPO} />
                          </Campo>
                          <p className="font-body text-label-md text-light-on-surface-variant">Fica registrado como decisão de {agente.nome}.</p>
                          <button type="submit" disabled={ocupado || (decisao === 'ajustar' && !previaAtual)} className={`${BOTAO.primario} self-start`}>
                            Confirmar: {decisao}
                          </button>
                        </>
                      )}
                      {erro && <Recado tom="erro">{erro}</Recado>}
                    </form>
                  )}
                </Secao>
              </>
            )}
          </Carga>
        </div>
      </aside>
    </div>
  );
}
