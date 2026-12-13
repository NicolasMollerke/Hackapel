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
import { baixarCsv } from '../lib/csv';
import { rotuloHoras } from '../lib/cenarios';
import { BOTAO } from '../lib/estilos';
import { diaDe, fmtDataHora, fmtHora, fmtInteiro, fmtNivel, hojeIso } from '../lib/formato';
import { pode, useAgente } from '../lib/sessao';
import {
  ErroApi,
  descartarRascunho,
  encerrarAviso,
  getAreasSugeridas,
  getMicrorregioes,
  publicarAviso,
  salvarRascunho,
  type Acao,
  type AreaSugerida,
  type Aviso,
  type AvisoEntrada,
  type PainelResumo,
} from '../services/api';
import { getPrevisoesAprovadas } from '../services/central';

const CLASSE_ROTULO = 'font-headline text-label-md text-light-on-surface';
const CLASSE_CAMPO =
  'w-full rounded border border-light-outline bg-light-surface-container-lowest px-gutter-md py-gutter-sm text-light-on-surface';

type Props = {
  resumo: PainelResumo | null;
  avisos: Carregamento<Aviso[]>;
};

/** Emissão de alerta para a população e avisos publicados (POST /alertas, GET /alertas). */
export function AvisosPublicados({ resumo, avisos }: Props) {
  const agente = useAgente();
  const regua = resumo?.regua.valor_m ?? null;

  // ---- Previsão de referência: só as aprovadas. Sem ela, o aviso é manual e exige justificativa.
  const aprovadas = useCarregar(getPrevisoesAprovadas, []);
  const [previsaoId, setPrevisaoId] = useState<number | null>(null);
  const previsao = aprovadas.dados?.find((p) => p.id === previsaoId) ?? null;

  const sugeridas = useCarregar<AreaSugerida[] | null>(
    () => (previsaoId ? getAreasSugeridas(previsaoId) : Promise.resolve(null)),
    [previsaoId],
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
  const [justificativa, setJustificativa] = useState('');
  /** Rascunho aberto: já gravado, ainda fora do app. */
  const [rascunho, setRascunho] = useState<Aviso | null>(null);
  const [publicando, setPublicando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [publicado, setPublicado] = useState<Aviso | null>(null);
  const [encerrando, setEncerrando] = useState<number | null>(null);

  // Ao trocar de previsão, as áreas sugeridas dela vêm marcadas.
  const [sugestaoAplicada, setSugestaoAplicada] = useState<AreaSugerida[] | null>(null);
  if (sugeridas.dados && sugeridas.dados !== sugestaoAplicada) {
    setSugestaoAplicada(sugeridas.dados);
    if (rascunho?.previsao_id !== previsaoId || previsaoId === null) setSelecionadas(new Set(sugeridas.dados.map((s) => s.id)));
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
    setSelecionadas((atual) => {
      const nova = new Set(atual);
      if (nova.has(id)) nova.delete(id);
      else nova.add(id);
      return nova;
    });
  };

  const carregarRascunho = (a: Aviso) => {
    setRascunho(a);
    setPrevisaoId(a.previsao_id);
    setSelecionadas(new Set(a.microrregioes.map((m) => m.id)));
    if (a.acao_mais_grave) setAcao(a.acao_mais_grave);
    setTitulo(a.titulo);
    setTituloEditado(true);
    setMensagem(a.mensagem);
    setMensagemEditada(true);
    setOrientacoes(a.orientacoes.join('\n'));
    setOrientacoesEditadas(true);
    setJustificativa(a.justificativa ?? '');
    const horas = a.expira_em ? Math.round((Date.parse(a.expira_em) - Date.parse(a.publicado_em)) / 3_600_000) : null;
    setVigencia(VIGENCIAS.find((v) => v.horas === horas)?.valor ?? '24');
  };
  const limparFormulario = () => {
    setRascunho(null);
    setPrevisaoId(null);
    setSelecionadas(new Set());
    setTituloEditado(false);
    setMensagemEditada(false);
    setOrientacoesEditadas(false);
    setJustificativa('');
  };

  const tentar = async (acao: () => Promise<void>) => {
    setPublicando(true);
    setErro(null);
    try {
      await acao();
      avisos.recarregar();
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.message : String(falha));
    } finally {
      setPublicando(false);
    }
  };

  const entrada = (): AvisoEntrada => ({
    titulo: tituloFinal.trim(),
    mensagem: mensagemFinal.trim(),
    orientacoes: listaOrientacoes,
    acao,
    microrregiao_ids: [...selecionadas],
    vigencia_horas: VIGENCIAS.find((v) => v.valor === vigencia)?.horas ?? null,
    previsao_id: previsaoId ?? undefined,
    justificativa: justificativa.trim() || undefined,
  });

  const gravarRascunho = () => {
    if (!tituloFinal.trim()) return setErro('Informe o título do aviso.');
    if (!mensagemFinal.trim()) return setErro('Informe a orientação à população.');
    if (selecionadas.size === 0) return setErro('Selecione pelo menos uma microrregião.');
    if (!previsaoId && !justificativa.trim()) return setErro('Aviso manual: escreva a justificativa.');
    void tentar(async () => setRascunho(await salvarRascunho(entrada(), rascunho?.id)));
  };

  // Publica exatamente o que está na tela: grava o rascunho de novo e confirma.
  const publicar = () =>
    tentar(async () => {
      if (!rascunho) return;
      const salvo = await salvarRascunho(entrada(), rascunho.id);
      setPublicado(await publicarAviso(salvo.id));
      limparFormulario();
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });

  const descartar = (id: number) =>
    tentar(async () => {
      await descartarRascunho(id);
      if (rascunho?.id === id) limparFormulario();
    });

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

  const [verTodos, setVerTodos] = useState(false);
  const tabela = useMemo(
    () =>
      (avisos.dados ?? [])
        .filter((a) => !a.rascunho)
        .filter((a) => verTodos || situacaoDoAviso(a) === 'em_vigor' || diaDe(a.publicado_em) === hojeIso())
        .sort((a, b) => b.publicado_em.localeCompare(a.publicado_em)),
    [avisos.dados, verTodos],
  );

  const rascunhos = (avisos.dados ?? []).filter((a) => a.rascunho);
  const domicilios = previsao?.domicilios_atingidos ?? null;

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-gutter-lg">
        <div className="flex flex-col gap-gutter-xs">
          <h1 className="font-headline text-headline-lg text-light-on-surface">Emissão de alerta para a população</h1>
          <p className="font-body text-body-md text-light-on-surface-variant">
            Prepare um rascunho, confira a prévia e só então publique. Nesta demonstração o envio é simulado.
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
            <span className="font-headline text-title-md">Aviso “{publicado.titulo}” publicado no app local. O envio foi simulado: nenhuma notificação saiu deste computador.</span>
          </div>
          <button type="button" onClick={() => setPublicado(null)} className="font-headline text-label-md underline shrink-0">
            Fechar
          </button>
        </div>
      )}

      {rascunhos.length > 0 && (
        <section className={`${CLASSE_CARTAO} flex flex-col gap-gutter-sm`}>
          <h2 className="font-headline text-title-lg text-light-on-surface">Rascunhos ({rascunhos.length})</h2>
          <ul className="divide-y divide-light-surface-variant">
            {rascunhos.map((a) => (
              <li key={a.id} className="py-gutter-sm flex flex-wrap items-center justify-between gap-gutter-sm">
                <span className="font-body text-body-md min-w-0">
                  <strong>{a.titulo}</strong> · {a.autor_nome}, {fmtDataHora(a.publicado_em)}
                  {rascunho?.id === a.id && ' · aberto abaixo'}
                </span>
                {pode(agente, 'revisao') && (
                  <span className="flex gap-gutter-sm">
                    <button type="button" onClick={() => carregarRascunho(a)} className={BOTAO.secundario}>Abrir</button>
                    <button type="button" disabled={publicando} onClick={() => void descartar(a.id)} className={BOTAO.secundario}>Descartar</button>
                  </span>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="grid lg:grid-cols-12 gap-gutter-lg items-start">
        <div className="lg:col-span-7 flex flex-col gap-gutter-lg">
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
                    onClick={() => setAcao(n.acao)}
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
            previsoes={aprovadas.dados}
            previsaoId={previsaoId}
            onPrevisao={setPrevisaoId}
            sugeridas={sugeridas.dados}
            carregandoSugeridas={sugeridas.carregando}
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

        <div className="lg:col-span-5 flex flex-col gap-gutter-lg lg:sticky lg:top-24">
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
                  Domicílios atingidos na previsão de referência (cidade toda)
                </dt>
                <dd className="font-mono text-title-md text-light-on-surface tabular-nums">{fmtInteiro(domicilios)}</dd>
              </div>
              <div className="py-gutter-sm flex items-center justify-between gap-gutter-md">
                <dt className="font-body text-body-md text-light-on-surface-variant">Previsão de referência</dt>
                <dd className="font-mono text-label-sm text-light-on-surface-variant tabular-nums text-right">
                  {previsao ? `#${previsao.id} · ${rotuloHoras(previsao.horizonte_horas)} · ${previsao.cenario ?? ''}` : 'nenhuma (aviso manual)'}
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
            <label className="flex flex-col gap-gutter-xs">
              <span className={CLASSE_ROTULO}>Justificativa {previsao ? '(opcional)' : '(obrigatória no aviso manual)'}</span>
              <textarea rows={2} value={justificativa} onChange={(e) => setJustificativa(e.target.value)} className={`${CLASSE_CAMPO} font-body text-body-md`} />
            </label>
            {!pode(agente, 'revisao') ? (
              <p className="font-body text-body-md text-light-on-surface-variant">Seu perfil só consulta os avisos.</p>
            ) : (
              <div className="flex flex-col gap-gutter-sm">
                <button type="button" onClick={gravarRascunho} disabled={publicando} className={rascunho ? BOTAO.secundario : BOTAO.primario}>
                  {rascunho ? 'Salvar mudanças no rascunho' : 'Salvar rascunho'}
                </button>
                {rascunho && pode(agente, 'publicacao') && (
                  <>
                    <p role="status" className="rounded bg-light-surface-container-low border border-light-outline-variant px-gutter-md py-gutter-sm font-body text-body-md text-light-on-surface">
                      Rascunho #{rascunho.id} salvo. Ao confirmar, o aviso aparece no app para {selecionadas.size}{' '}
                      {selecionadas.size === 1 ? 'microrregião' : 'microrregiões'}. O envio é simulado.
                    </p>
                    <button type="button" onClick={() => void publicar()} disabled={publicando} className={BOTAO.primario}>
                      <span className="material-symbols-outlined text-title-lg" aria-hidden="true">campaign</span>
                      {publicando ? 'Publicando…' : 'Confirmar e publicar'}
                    </button>
                  </>
                )}
                {rascunho && !pode(agente, 'publicacao') && (
                  <p className="font-body text-body-md text-light-on-surface-variant">Rascunho salvo. Falta alguém com perfil de publicação confirmar.</p>
                )}
                {rascunho && <button type="button" onClick={limparFormulario} className={BOTAO.secundario}>Começar outro aviso</button>}
              </div>
            )}
          </article>
        </div>
      </section>

      {avisos.erro ? (
        <p role="alert" className="font-body text-body-md text-light-error">Avisos publicados: {avisos.erro.message}</p>
      ) : avisos.carregando && !avisos.dados ? (
        <div className={`${CLASSE_CARTAO} h-40 animate-pulse`} aria-label="Carregando avisos" />
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-gutter-md">
            <label className="inline-flex items-center gap-gutter-sm min-h-11 font-body text-body-md">
              <input type="checkbox" checked={verTodos} onChange={(e) => setVerTodos(e.target.checked)} className="w-4 h-4" />
              Mostrar também os avisos antigos
            </label>
            <button type="button" className={BOTAO.secundario} onClick={() => baixarCsv('avisos', ['id', 'publicado_em', 'titulo', 'mensagem', 'nivel', 'areas', 'previsao_id', 'autor', 'justificativa', 'expira_em', 'situacao'],
              (avisos.dados ?? []).filter((a) => !a.rascunho).map((a) => [a.id, a.publicado_em, a.titulo, a.mensagem, a.acao_mais_grave, a.microrregioes.map((m) => m.nome).join(', '), a.previsao_id, a.autor_nome, a.justificativa, a.expira_em, situacaoDoAviso(a)]))}>
              Baixar CSV de todos
            </button>
          </div>
          <TabelaAvisos titulo={verTodos ? 'Todos os avisos' : 'Avisos em vigor e de hoje'} avisos={tabela} encerrando={encerrando} onEncerrar={encerrar} podeEncerrar={pode(agente, 'publicacao')} />
        </>
      )}
    </>
  );
}
