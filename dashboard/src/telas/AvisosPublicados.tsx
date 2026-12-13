import { useMemo, useState } from 'react';

import { CLASSE_CARTAO } from '../components/Cartao';
import { AreasDestino } from '../components/avisos/AreasDestino';
import { PreviaApp } from '../components/avisos/PreviaApp';
import { TabelaAvisos } from '../components/avisos/TabelaAvisos';
import type { Carregamento } from '../hooks/useCarregar';
import { useCarregar } from '../hooks/useCarregar';
import {
  ESTILO_NIVEL,
  NIVEIS,
  ORIENTACOES_PADRAO,
  VIGENCIAS,
  mensagemPadrao,
  situacaoDoAviso,
  tituloPadrao,
} from '../lib/avisos';
import { diaDe, fmtHora, fmtInteiro, fmtNivel, hojeIso, rotuloHorizonte } from '../lib/formato';
import { NOME_CENARIO, NOME_STATUS } from '../lib/risco';
import {
  ErroApi,
  emitirAviso,
  encerrarAviso,
  getAreasSugeridas,
  getMicrorregioes,
  type Acao,
  type AreaSugerida,
  type Aviso,
  type AvisoEntrada,
  type Cenario,
  type PainelResumo,
} from '../services/api';

const CLASSE_ROTULO = 'font-headline text-label-md text-light-on-surface';
const CLASSE_CAMPO =
  'w-full rounded border border-light-outline bg-light-surface-container-lowest px-gutter-md py-gutter-sm text-light-on-surface';

type Props = {
  resumo: PainelResumo | null;
  avisos: Carregamento<Aviso[]>;
};

/** Emissão de alerta para a população e avisos publicados (POST /alertas, GET /alertas). */
export function AvisosPublicados({ resumo, avisos }: Props) {
  const regua = resumo?.regua.valor_m ?? null;
  const horizontes = resumo?.horizontes.map((h) => h.horizonte_dias) ?? [];

  // ---- Previsão de referência (dia e cenário)
  const [horizonte, setHorizonte] = useState(0);
  const [cenario, setCenario] = useState<Cenario>('resiste');
  const dadosHorizonte = resumo?.horizontes.find((h) => h.horizonte_dias === horizonte) ?? null;
  const previsao = dadosHorizonte?.previsoes[cenario] ?? null;
  const previsaoValidada = previsao?.status === 'aprovada' || previsao?.status === 'ajustada';

  const sugeridas = useCarregar<AreaSugerida[] | null>(
    () => (previsao ? getAreasSugeridas(previsao.id) : Promise.resolve(null)),
    [previsao?.id ?? null],
  );
  const microrregioes = useCarregar(getMicrorregioes, []);

  // ---- Formulário
  const [acao, setAcao] = useState<Acao>('preparar_saida');
  const [selecionadas, setSelecionadas] = useState<Set<number>>(new Set());
  const [titulo, setTitulo] = useState('');
  const [tituloEditado, setTituloEditado] = useState(false);
  const [mensagem, setMensagem] = useState('');
  const [mensagemEditada, setMensagemEditada] = useState(false);
  const [orientacoes, setOrientacoes] = useState(ORIENTACOES_PADRAO.preparar_saida.join('\n'));
  const [orientacoesEditadas, setOrientacoesEditadas] = useState(false);
  const [vigencia, setVigencia] = useState('24');
  const [confirmando, setConfirmando] = useState(false);
  const [publicando, setPublicando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [publicado, setPublicado] = useState<Aviso | null>(null);
  const [encerrando, setEncerrando] = useState<number | null>(null);

  // Ao trocar de previsão, as áreas sugeridas dela vêm marcadas.
  const [sugestaoAplicada, setSugestaoAplicada] = useState<AreaSugerida[] | null>(null);
  if (sugeridas.dados && sugeridas.dados !== sugestaoAplicada) {
    setSugestaoAplicada(sugeridas.dados);
    setSelecionadas(new Set(sugeridas.dados.map((s) => s.id)));
  }

  const nomesSelecionados = useMemo(() => {
    const nomes = new Map<number, string>();
    for (const m of microrregioes.dados ?? []) nomes.set(m.id, m.nome);
    for (const s of sugeridas.dados ?? []) nomes.set(s.id, s.nome);
    // Sugeridas primeiro (mais graves antes), depois as demais em ordem alfabética.
    const ordem = (sugeridas.dados ?? []).map((s) => s.id);
    return [...selecionadas]
      .sort((a, b) => {
        const ia = ordem.indexOf(a);
        const ib = ordem.indexOf(b);
        if (ia >= 0 || ib >= 0) return (ia < 0 ? Infinity : ia) - (ib < 0 ? Infinity : ib);
        return (nomes.get(a) ?? '').localeCompare(nomes.get(b) ?? '', 'pt-BR');
      })
      .map((id) => nomes.get(id) ?? `#${id}`);
  }, [selecionadas, microrregioes.dados, sugeridas.dados]);

  // Textos sugeridos acompanham nível e áreas até a pessoa editar.
  const tituloFinal = tituloEditado ? titulo : tituloPadrao(acao, nomesSelecionados);
  const mensagemFinal = mensagemEditada ? mensagem : mensagemPadrao(acao, regua);
  const orientacoesTexto = orientacoesEditadas ? orientacoes : ORIENTACOES_PADRAO[acao].join('\n');
  const listaOrientacoes = orientacoesTexto.split('\n').map((o) => o.trim()).filter(Boolean);

  const alternar = (id: number) => {
    setConfirmando(false);
    setSelecionadas((atual) => {
      const nova = new Set(atual);
      if (nova.has(id)) nova.delete(id);
      else nova.add(id);
      return nova;
    });
  };

  const publicar = async () => {
    setErro(null);
    if (!tituloFinal.trim()) return setErro('Informe o título do aviso.');
    if (!mensagemFinal.trim()) return setErro('Informe a orientação à população.');
    if (selecionadas.size === 0) return setErro('Selecione pelo menos uma microrregião.');
    if (!confirmando) return setConfirmando(true);

    const entrada: AvisoEntrada = {
      titulo: tituloFinal.trim(),
      mensagem: mensagemFinal.trim(),
      orientacoes: listaOrientacoes,
      acao,
      microrregiao_ids: [...selecionadas],
      vigencia_horas: VIGENCIAS.find((v) => v.valor === vigencia)?.horas ?? null,
    };
    if (previsao && previsaoValidada) entrada.previsao_id = previsao.id;

    setPublicando(true);
    try {
      const aviso = await emitirAviso(entrada);
      setPublicado(aviso);
      setConfirmando(false);
      setTitulo('');
      setTituloEditado(false);
      setMensagem('');
      setMensagemEditada(false);
      avisos.recarregar();
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.message : String(falha));
      setConfirmando(false);
    } finally {
      setPublicando(false);
    }
  };

  const encerrar = async (id: number) => {
    setEncerrando(id);
    setErro(null);
    try {
      await encerrarAviso(id);
      avisos.recarregar();
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.message : String(falha));
    } finally {
      setEncerrando(null);
    }
  };

  const tabela = useMemo(
    () =>
      (avisos.dados ?? [])
        .filter((a) => situacaoDoAviso(a) === 'em_vigor' || diaDe(a.publicado_em) === hojeIso())
        .sort((a, b) => b.publicado_em.localeCompare(a.publicado_em)),
    [avisos.dados],
  );

  const domicilios = dadosHorizonte?.domicilios_central[cenario] ?? null;

  return (
    <>
      <div className="flex items-end justify-between gap-gutter-lg">
        <div className="flex flex-col gap-gutter-xs">
          <h1 className="font-headline text-headline-lg text-light-on-surface">Emissão de alerta para a população</h1>
          <p className="font-body text-body-md text-light-on-surface-variant">
            Defina o nível de risco, as áreas atingidas e a orientação oficial que aparece no app.
          </p>
        </div>
        {regua && (
          <div className="px-gutter-md py-gutter-xs rounded bg-light-surface-container-low border border-light-outline-variant flex items-center gap-gutter-sm shrink-0">
            <span className="material-symbols-outlined text-title-lg text-light-primary" aria-hidden="true">water</span>
            <span className="font-mono text-mono-md text-light-on-surface tabular-nums">
              Régua: {fmtNivel(regua)} m{resumo?.regua.medido_em ? ` (${fmtHora(resumo.regua.medido_em)})` : ''}
            </span>
          </div>
        )}
      </div>

      {publicado && (
        <div role="status" className="w-full rounded-md bg-risk-normal-container text-on-risk-normal-container border border-risk-normal px-gutter-lg py-gutter-md flex items-center justify-between gap-gutter-md">
          <div className="flex items-center gap-gutter-sm">
            <span className="material-symbols-outlined text-title-lg shrink-0" aria-hidden="true">check_circle</span>
            <span className="font-headline text-title-md">Aviso “{publicado.titulo}” publicado. Ele já aparece no app.</span>
          </div>
          <button type="button" onClick={() => setPublicado(null)} className="font-headline text-label-md underline shrink-0">
            Fechar
          </button>
        </div>
      )}

      {previsao && !previsaoValidada && (
        <div role="note" className="w-full rounded-md bg-risk-attention-container text-on-risk-attention-container border border-risk-attention px-gutter-lg py-gutter-sm flex items-center gap-gutter-sm">
          <span className="material-symbols-outlined text-title-lg shrink-0" aria-hidden="true">info</span>
          <span className="font-body text-body-md">
            A previsão de {rotuloHorizonte(horizonte).toLowerCase()} ({NOME_CENARIO[cenario].toLowerCase()}) está{' '}
            <strong>{NOME_STATUS[previsao.status].toLowerCase()}</strong>: as áreas são só uma sugestão e o aviso sai sem previsão de
            referência. <a href="#validar-previsoes" className="underline font-headline">Validar previsões</a>
          </span>
        </div>
      )}

      <section className="grid grid-cols-12 gap-gutter-lg items-start">
        <div className="col-span-7 flex flex-col gap-gutter-lg">
          {/* 1. Nível */}
          <article className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
            <header className="flex items-center justify-between gap-gutter-sm">
              <h2 className="font-headline text-title-lg text-light-on-surface">1. Nível de alerta</h2>
              <span className="font-body text-label-sm text-light-on-surface-variant">Vale para todas as áreas marcadas</span>
            </header>
            <div role="radiogroup" aria-label="Nível de alerta" className="grid grid-cols-3 gap-gutter-sm">
              {NIVEIS.map((n) => {
                const ativo = n.acao === acao;
                const estilo = ESTILO_NIVEL[n.acao];
                return (
                  <button
                    key={n.acao}
                    type="button"
                    role="radio"
                    aria-checked={ativo}
                    onClick={() => {
                      setAcao(n.acao);
                      setConfirmando(false);
                    }}
                    className={`min-h-[72px] p-gutter-md rounded text-left flex flex-col justify-between gap-gutter-xs ${
                      ativo ? `border-2 ${estilo.cartao}` : 'border border-light-outline-variant bg-light-surface-container-low hover:bg-light-surface-container'
                    }`}
                  >
                    <span className="inline-flex items-start gap-gutter-xs">
                      <span className={`w-3 h-3 mt-1 rounded-full shrink-0 ${estilo.ponto}`} aria-hidden="true" />
                      <span className={`font-headline text-title-md ${ativo ? estilo.texto : 'text-light-on-surface'}`}>{n.rotulo}</span>
                    </span>
                    <span className={`font-body text-label-sm ${ativo ? estilo.texto : 'text-light-on-surface-variant'}`}>{n.descricao}</span>
                  </button>
                );
              })}
            </div>
          </article>

          {/* 2. Áreas */}
          <AreasDestino
            horizontes={horizontes.length ? horizontes : [0]}
            horizonte={horizonte}
            onHorizonte={setHorizonte}
            cenario={cenario}
            onCenario={setCenario}
            sugeridas={sugeridas.dados}
            carregandoSugeridas={sugeridas.carregando}
            semPrevisao={!previsao}
            microrregioes={microrregioes.dados}
            selecionadas={selecionadas}
            onAlternar={alternar}
            onMarcarSugeridas={() => setSelecionadas(new Set((sugeridas.dados ?? []).map((s) => s.id)))}
            onLimpar={() => setSelecionadas(new Set())}
          />
          {sugeridas.erro && (
            <p role="alert" className="font-body text-body-md text-light-error">Áreas sugeridas: {sugeridas.erro.message}</p>
          )}

          {/* 3. Mensagem */}
          <article className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
            <header className="flex items-center justify-between gap-gutter-sm">
              <h2 className="font-headline text-title-lg text-light-on-surface">3. Mensagem oficial</h2>
              <span className="font-body text-label-sm text-light-on-surface-variant">Texto sugerido; edite à vontade</span>
            </header>
            <label className="flex flex-col gap-gutter-xs">
              <span className={CLASSE_ROTULO}>Título do aviso</span>
              <input
                maxLength={200}
                value={tituloFinal}
                onChange={(e) => {
                  setTitulo(e.target.value);
                  setTituloEditado(true);
                }}
                className={`${CLASSE_CAMPO} min-h-[44px] font-headline text-title-md`}
              />
            </label>
            <label className="flex flex-col gap-gutter-xs">
              <span className={CLASSE_ROTULO}>Orientação à população</span>
              <textarea
                rows={3}
                maxLength={2000}
                value={mensagemFinal}
                onChange={(e) => {
                  setMensagem(e.target.value);
                  setMensagemEditada(true);
                }}
                className={`${CLASSE_CAMPO} font-body text-body-md`}
              />
            </label>
            <label className="flex flex-col gap-gutter-xs">
              <span className={CLASSE_ROTULO}>O que fazer (uma orientação por linha, até 10)</span>
              <textarea
                rows={4}
                value={orientacoesTexto}
                onChange={(e) => {
                  setOrientacoes(e.target.value);
                  setOrientacoesEditadas(true);
                }}
                className={`${CLASSE_CAMPO} font-body text-body-md`}
              />
            </label>
            {(tituloEditado || mensagemEditada || orientacoesEditadas) && (
              <button
                type="button"
                onClick={() => {
                  setTituloEditado(false);
                  setMensagemEditada(false);
                  setOrientacoesEditadas(false);
                }}
                className="self-start font-headline text-label-md text-light-primary underline"
              >
                Voltar ao texto sugerido
              </button>
            )}
            <div className="grid grid-cols-2 gap-gutter-md pt-gutter-sm border-t border-light-surface-variant">
              <div className="flex flex-col gap-gutter-xs">
                <span className={CLASSE_ROTULO}>Onde aparece</span>
                <span className="font-body text-body-md text-light-on-surface-variant">
                  Na aba Avisos e no Mapa do app, para quem está nas áreas marcadas.
                </span>
              </div>
              <label className="flex flex-col gap-gutter-xs">
                <span className={CLASSE_ROTULO}>Vigência do aviso</span>
                <select value={vigencia} onChange={(e) => setVigencia(e.target.value)} className={`${CLASSE_CAMPO} min-h-[44px] font-body text-body-md`}>
                  {VIGENCIAS.map((v) => (
                    <option key={v.valor} value={v.valor}>
                      {v.rotulo}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </article>
        </div>

        <div className="col-span-5 flex flex-col gap-gutter-lg sticky top-24">
          <PreviaApp acao={acao} titulo={tituloFinal} mensagem={mensagemFinal} orientacoes={listaOrientacoes} areas={nomesSelecionados} regua={regua} />

          <article className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
            <h2 className="font-headline text-title-lg text-light-on-surface">Resumo antes da emissão</h2>
            <dl className="divide-y divide-light-surface-variant">
              <div className="py-gutter-sm flex items-center justify-between gap-gutter-md">
                <dt className="font-body text-body-md text-light-on-surface-variant">Microrregiões marcadas</dt>
                <dd className="font-mono text-title-md text-light-on-surface tabular-nums">{selecionadas.size}</dd>
              </div>
              <div className="py-gutter-sm flex items-center justify-between gap-gutter-md">
                <dt className="font-body text-body-md text-light-on-surface-variant">
                  Domicílios atingidos na previsão ({rotuloHorizonte(horizonte).toLowerCase()}, {NOME_CENARIO[cenario].toLowerCase()}, cidade toda)
                </dt>
                <dd className="font-mono text-title-md text-light-on-surface tabular-nums">{fmtInteiro(domicilios)}</dd>
              </div>
              <div className="py-gutter-sm flex items-center justify-between gap-gutter-md">
                <dt className="font-body text-body-md text-light-on-surface-variant">Previsão de referência</dt>
                <dd className="font-mono text-label-sm text-light-on-surface-variant tabular-nums text-right">
                  {previsao && previsaoValidada
                    ? `#${previsao.id} · ${NOME_STATUS[previsao.status]}`
                    : 'nenhuma (previsão não validada)'}
                </dd>
              </div>
              <div className="py-gutter-sm flex items-center justify-between gap-gutter-md">
                <dt className="font-body text-body-md text-light-on-surface-variant">Vigência</dt>
                <dd className="font-headline text-label-md text-light-on-surface">{VIGENCIAS.find((v) => v.valor === vigencia)?.rotulo}</dd>
              </div>
            </dl>

            {erro && (
              <p role="alert" className="font-body text-body-md text-light-error">
                {erro}
              </p>
            )}
            {confirmando && (
              <p role="status" className="rounded bg-light-surface-container-low border border-light-outline-variant px-gutter-md py-gutter-sm font-body text-body-md text-light-on-surface">
                O aviso aparece no app para {selecionadas.size} {selecionadas.size === 1 ? 'microrregião' : 'microrregiões'} assim que for publicado. Confirma?
              </p>
            )}

            <div className="flex flex-col gap-gutter-sm">
              <button
                type="button"
                onClick={publicar}
                disabled={publicando}
                className="w-full min-h-[48px] px-gutter-lg py-gutter-sm bg-light-primary text-light-on-primary rounded font-headline inline-flex items-center justify-center gap-gutter-sm hover:bg-light-primary-container disabled:opacity-60"
              >
                <span className="material-symbols-outlined text-title-lg" aria-hidden="true">campaign</span>
                <span className="font-headline text-label-lg">
                  {publicando ? 'Publicando…' : confirmando ? 'Confirmar e publicar' : 'Publicar alerta agora'}
                </span>
              </button>
              {confirmando && (
                <button type="button" onClick={() => setConfirmando(false)} className="w-full min-h-10 px-gutter-md rounded border border-light-outline text-light-primary font-headline text-label-md hover:bg-light-surface-container-low">
                  Cancelar
                </button>
              )}
            </div>
          </article>
        </div>
      </section>

      {avisos.erro ? (
        <p role="alert" className="font-body text-body-md text-light-error">Avisos publicados: {avisos.erro.message}</p>
      ) : avisos.carregando && !avisos.dados ? (
        <div className={`${CLASSE_CARTAO} h-40 animate-pulse`} aria-label="Carregando avisos" />
      ) : (
        <TabelaAvisos avisos={tabela} encerrando={encerrando} onEncerrar={encerrar} />
      )}
    </>
  );
}
