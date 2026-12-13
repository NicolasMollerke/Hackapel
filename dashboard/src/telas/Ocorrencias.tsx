import { useCallback, useMemo, useState, type FormEvent } from 'react';

import { CLASSE_CARTAO } from '../components/Cartao';
import { Historico } from '../components/Historico';
import { MapaComCamadas } from '../components/Mapa';
import type { Camada } from '../components/MapaCamadas';
import { Cabecalho, Campo, Carga, Recado, Selo, Vazio } from '../components/ui';
import { useAcao } from '../hooks/useAcao';
import { useAgora } from '../hooks/useAgora';
import { useCarregar } from '../hooks/useCarregar';
import { useAtualizar } from '../hooks/useNovidades';
import { baixarCsv } from '../lib/csv';
import { BOTAO, CAMPO } from '../lib/estilos';
import { fmtDataHora, fmtInteiro } from '../lib/formato';
import { pontos, semAcento, type Caixa } from '../lib/geo';
import { CLASSE_PRIORIDADE, COR_PRIORIDADE, NOME_PRIORIDADE, NOME_SITUACAO, NOME_TIPO, aberta, ehSos, haQuanto } from '../lib/operacoes';
import { pode, useAgente } from '../lib/sessao';
import { NOME_MARCA, resumoToques } from '../lib/sos';
import {
  getOcorrencias, getResponsaveis, mudarOcorrencia, registrarOcorrencia, type MudancaOcorrencia, type Ocorrencia, type Prioridade, type TipoOcorrencia,
} from '../services/operacoes';

const TIPOS = Object.keys(NOME_TIPO) as TipoOcorrencia[];
const PRIORIDADES = Object.keys(NOME_PRIORIDADE) as Prioridade[];
const SIMULADO = 'bg-risk-attention-container text-on-risk-attention-container';

export function Ocorrencias({ onMudou }: { onMudou: () => void }) {
  const agente = useAgente();
  const agora = useAgora();
  const carga = useCarregar(getOcorrencias, []);
  const equipe = useCarregar(getResponsaveis, []);
  const { recarregar } = carga;
  useAtualizar(recarregar);
  const atualizar = useCallback(() => {
    recarregar();
    onMudou();
  }, [recarregar, onMudou]);

  const [situacao, setSituacao] = useState('abertas');
  const [tipo, setTipo] = useState('');
  const [responsavel, setResponsavel] = useState('');
  const [busca, setBusca] = useState('');
  const [atual, setAtual] = useState<Ocorrencia | null>(null); // como estava ao abrir: a lista se atualiza sozinha, a ficha não
  const [foco, setFoco] = useState<{ caixa: Caixa } | null>(null);
  const [registrando, setRegistrando] = useState(false);

  const todas = useMemo(() => carga.dados ?? [], [carga.dados]);
  const lista = useMemo(() => {
    const q = semAcento(busca.trim());
    return todas.filter((o) =>
      (situacao === 'todas' || (situacao === 'abertas' ? aberta(o) : situacao === 'sos' ? aberta(o) && ehSos(o) : o.situacao === situacao)) &&
      (!tipo || o.tipo === tipo) &&
      (!responsavel || (responsavel === 'nenhum' ? !o.responsavel_id : String(o.responsavel_id) === responsavel)) &&
      (!q || semAcento(`${o.id} ${o.descricao ?? ''} ${o.endereco ?? ''}`).includes(q)));
  }, [todas, situacao, tipo, responsavel, busca]);
  const escolhida = atual?.id ?? null;
  const naLista = todas.find((o) => o.id === escolhida);
  const escolher = (id: number) => setAtual(todas.find((o) => o.id === id) ?? null);

  const camadas = useMemo<Camada[]>(() => {
    const noMapa = lista.filter((o) => o.lat !== null && o.lon !== null).map((o) => ({ id: o.id, lon: o.lon!, lat: o.lat!, prioridade: o.prioridade }));
    return [
      ...[...PRIORIDADES].reverse().map((p): Camada => ({ id: p, tipo: 'ponto', cor: COR_PRIORIDADE[p], tamanho: p === 'critica' ? 9 : 7, clicavel: true, dados: pontos(noMapa.filter((o) => o.prioridade === p)) })),
      { id: 'escolhida', tipo: 'ponto', cor: '#001835', tamanho: 4, dados: pontos(noMapa.filter((o) => o.id === escolhida)) },
    ];
  }, [lista, escolhida]);

  const abrir = (o: Ocorrencia) => {
    setAtual(o);
    if (o.lat !== null && o.lon !== null) setFoco({ caixa: [o.lon - 0.006, o.lat - 0.005, o.lon + 0.006, o.lat + 0.005] });
  };

  return (
    <>
      <Cabecalho titulo="Ocorrências e SOS" texto="O que chega do app e o que a central registra. As regras sugerem a prioridade; quem decide é uma pessoa. Nenhum SOS é descartado sozinho.">
        {pode(agente, 'revisao') && <button type="button" className={BOTAO.primario} onClick={() => setRegistrando((r) => !r)}>{registrando ? 'Fechar registro' : 'Registrar ocorrência'}</button>}
        <button type="button" className={BOTAO.secundario} onClick={() => baixarCsv('ocorrencias',
          ['id', 'ficticia', 'origem', 'tipo_enviado', 'tipo', 'prioridade', 'situacao', 'descricao', 'pessoas', 'lat', 'lon', 'criada_em', 'recebida_em', 'responsavel', 'desfecho', 'encerrada_em', 'repetida_de'],
          lista.map((o) => [o.id, o.ficticia, o.origem, NOME_TIPO[o.tipo_original], NOME_TIPO[o.tipo], NOME_PRIORIDADE[o.prioridade], NOME_SITUACAO[o.situacao], o.descricao, o.pessoas, o.lat, o.lon, o.criada_em, o.recebida_em, o.responsavel_nome, o.desfecho, o.encerrada_em, o.duplicada_de_id]))}>
          Baixar CSV
        </button>
      </Cabecalho>
      <Recado tom="atencao">Demonstração local: nada aqui aciona a Defesa Civil, os Bombeiros ou qualquer equipe real.</Recado>
      {registrando && <NovaOcorrencia onPronto={atualizar} />}

      <section aria-label="Filtros" className="grid sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md">
        <Campo rotulo="Mostrar">
          <select value={situacao} onChange={(e) => setSituacao(e.target.value)} className={CAMPO}>
            <option value="abertas">Todas as abertas</option>
            <option value="sos">SOS e críticas abertas</option>
            <option value="recebida">Recebidas, sem atendimento</option>
            <option value="em_atendimento">Em atendimento</option>
            <option value="atendida">Atendidas</option>
            <option value="encerrada">Encerradas</option>
            <option value="todas">Todas</option>
          </select>
        </Campo>
        <Campo rotulo="Tipo">
          <select value={tipo} onChange={(e) => setTipo(e.target.value)} className={CAMPO}>
            <option value="">Todos</option>
            {TIPOS.map((t) => <option key={t} value={t}>{NOME_TIPO[t]}</option>)}
          </select>
        </Campo>
        <Campo rotulo="Responsável">
          <select value={responsavel} onChange={(e) => setResponsavel(e.target.value)} className={CAMPO}>
            <option value="">Qualquer um</option>
            <option value="nenhum">Sem responsável</option>
            {(equipe.dados ?? []).map((a) => <option key={a.id} value={a.id}>{a.nome}</option>)}
          </select>
        </Campo>
        <Campo rotulo="Buscar no texto"><input type="search" value={busca} onChange={(e) => setBusca(e.target.value)} className={CAMPO} /></Campo>
      </section>

      <Carga carga={carga} altura="h-96">
        <div className="grid lg:grid-cols-12 gap-gutter-lg items-start">
          <section className="lg:col-span-5 flex flex-col gap-gutter-sm min-w-0" aria-label={`${lista.length} ocorrências`}>
            {lista.length === 0 && <Vazio titulo="Nenhuma ocorrência com estes filtros" />}
            <ul className="flex flex-col gap-gutter-sm max-h-[70vh] overflow-y-auto">
              {lista.map((o) => (
                <li key={o.id}>
                  <button
                    type="button"
                    aria-pressed={o.id === escolhida}
                    onClick={() => abrir(o)}
                    className={`w-full text-left rounded-md border p-gutter-md flex flex-col gap-gutter-xs focus-visible:outline-2 focus-visible:outline-light-primary ${o.id === escolhida ? 'border-light-primary bg-light-surface-container' : 'border-light-outline-variant bg-light-surface-container-lowest hover:bg-light-surface-container-low'}`}
                  >
                    <span className="flex flex-wrap items-center gap-gutter-xs">
                      <Selo className={CLASSE_PRIORIDADE[o.prioridade]}>{NOME_PRIORIDADE[o.prioridade]}</Selo>
                      <strong className="font-headline text-title-md">{NOME_TIPO[o.tipo]}</strong>
                      {o.ficticia && <Selo className={SIMULADO}>Fictícia</Selo>}
                      {o.toques > 1 && <Selo className="bg-light-surface-container text-light-on-surface">{o.toques} toques</Selo>}
                      {o.marcas.map((m) => <Selo key={m} className={SIMULADO}>{NOME_MARCA[m] ?? m}</Selo>)}
                      {aberta(o) && o.proximas.length > 0 && <Selo className={SIMULADO}>Possível repetição</Selo>}
                    </span>
                    <span className="font-body text-body-md line-clamp-2">{o.descricao ?? 'Sem texto'}</span>
                    <span className="font-body text-label-md text-light-on-surface-variant">
                      #{o.id} · {haQuanto(o.criada_em, agora)} · {NOME_SITUACAO[o.situacao]} · {o.responsavel_nome ?? 'sem responsável'}
                      {!o.triagem_revisada && ' · triagem não conferida'}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
          <div className="lg:col-span-7 flex flex-col gap-gutter-lg min-w-0">
            <div className="h-80 rounded-md overflow-hidden border border-light-outline-variant">
              <MapaComCamadas rotulo="Mapa das ocorrências listadas" camadas={camadas} foco={foco} onClicar={(_, p) => escolher(Number(p.id))} />
            </div>
            {atual ? (
              <>
                {naLista && naLista.versao > atual.versao && (
                  <Recado tom="atencao">
                    <span className="flex flex-wrap items-center gap-gutter-md">
                      Outra pessoa mudou esta ocorrência enquanto você lia. O que você escreveu continua aqui.
                      <button type="button" className={BOTAO.secundario} onClick={() => setAtual(naLista)}>Ver como está agora</button>
                    </span>
                  </Recado>
                )}
                {/* `key`: trocar de ocorrência ou gravar uma versão nova zera o formulário. */}
                <Ficha key={`${atual.id}-${atual.versao}`} o={atual} equipe={equipe.dados ?? []} onMudou={(nova) => { setAtual(nova); atualizar(); }} onAbrir={escolher} />
              </>
            ) : (
              <p className="font-body text-body-md text-light-on-surface-variant">Escolha uma ocorrência na lista ou no mapa.</p>
            )}
          </div>
        </div>
      </Carga>
    </>
  );
}

function Ficha({ o, equipe, onMudou, onAbrir }: { o: Ocorrencia; equipe: { id: number; nome: string }[]; onMudou: (nova: Ocorrencia) => void; onAbrir: (id: number) => void }) {
  const agente = useAgente();
  const { ocupado, erro, executar } = useAcao();
  const [tipo, setTipo] = useState(o.tipo);
  const [prioridade, setPrioridade] = useState(o.prioridade);
  const [responsavel, setResponsavel] = useState(String(o.responsavel_id ?? ''));
  const [motivo, setMotivo] = useState('');
  const mudar = (m: MudancaOcorrencia) => void executar(async () => onMudou(await mudarOcorrencia(o, { ...m, motivo: motivo.trim() || undefined })), 'Salvo');
  const triagemMudou = tipo !== o.tipo || prioridade !== o.prioridade;

  return (
    <article className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`} aria-label={`Ocorrência ${o.id}`}>
      <header className="flex flex-wrap items-center gap-gutter-sm">
        <h2 className="font-headline text-title-lg">#{o.id} · {NOME_TIPO[o.tipo]}</h2>
        <Selo className={CLASSE_PRIORIDADE[o.prioridade]}>{NOME_PRIORIDADE[o.prioridade]}</Selo>
        <Selo className="bg-light-surface-container text-light-on-surface">{NOME_SITUACAO[o.situacao]}</Selo>
      </header>
      <section className="rounded bg-light-surface-container-low p-gutter-md flex flex-col gap-gutter-xs font-body text-body-md">
        <h3 className="font-headline text-label-md">Enviado {o.origem === 'app' ? 'pelo app' : 'pela central'} como “{NOME_TIPO[o.tipo_original]}”. Este texto não muda.</h3>
        <p className="whitespace-pre-wrap">{o.descricao ?? 'Sem texto'}</p>
        <p className="text-label-md text-light-on-surface-variant">
          {[`Criada ${fmtDataHora(o.criada_em)}`, `recebida ${fmtDataHora(o.recebida_em)}`, o.pessoas && `${o.pessoas} pessoas`, o.endereco,
            o.contato && `contato: ${o.contato}`, o.lat === null ? 'sem localização' : `posição ${o.precisao_m === null ? 'sem precisão informada' : `com erro de até ${fmtInteiro(o.precisao_m)} m`}`].filter(Boolean).join(' · ')}
        </p>
      </section>
      <p className="font-body text-label-md">
        <strong>Sugestão das regras:</strong> prioridade {NOME_PRIORIDADE[o.triagem.prioridade].toLowerCase()}
        {o.triagem.tipo_sugerido !== o.tipo_original && `, tratar como “${NOME_TIPO[o.triagem.tipo_sugerido]}”`}. Motivos: {o.triagem.motivos.join('; ')}.
        {o.triagem_revisada ? ' Conferida por uma pessoa.' : ' Ainda não conferida.'}
      </p>
      {(o.toques > 1 || o.marcas.length > 0) && (
        <section aria-label="Toques e marcas" className="flex flex-col gap-gutter-xs font-body text-body-md">
          {resumoToques(o) && <p><strong>{resumoToques(o)}.</strong> Os toques do mesmo aparelho foram somados neste pedido, sem criar outros.</p>}
          {o.marcas.length > 0 && <p>Para conferir: {o.marcas.map((m) => NOME_MARCA[m] ?? m).join('; ')}. Nenhuma marca tira o pedido da fila.</p>}
          {o.historico.length > 1 && (
            <details>
              <summary className="font-headline text-label-md min-h-11 flex items-center cursor-pointer underline">Posição a cada toque</summary>
              <ol className="text-label-md text-light-on-surface-variant">
                {o.historico.map((h) => <li key={`${h.em}-${h.toques}`}>{fmtDataHora(h.em)} · {h.toques} {h.toques === 1 ? 'toque' : 'toques'} · {h.lat === null ? 'sem posição' : `${h.lat.toFixed(5)}, ${h.lon!.toFixed(5)}`}</li>)}
              </ol>
            </details>
          )}
        </section>
      )}
      {o.proximas.length > 0 && (
        <Recado>
          Possível repetição de outro aparelho no mesmo lugar (até 200 m e 3 h). Confira antes de unir:{' '}
          {o.proximas.map((id) => <button key={id} type="button" className="underline min-h-11 px-gutter-xs" onClick={() => onAbrir(id)}>#{id}</button>)}
        </Recado>
      )}
      {o.desfecho && <p className="font-body text-body-md"><strong>Desfecho:</strong> {o.desfecho}{o.duplicada_de_id && ` (repetida de #${o.duplicada_de_id})`}</p>}

      {pode(agente, 'revisao') && (
        <div className="flex flex-col gap-gutter-md border-t border-light-surface-variant pt-gutter-md">
          {aberta(o) && (
            <div className="grid sm:grid-cols-3 gap-gutter-md">
              <Campo rotulo="Tipo"><select value={tipo} onChange={(e) => setTipo(e.target.value as TipoOcorrencia)} className={CAMPO}>{TIPOS.map((t) => <option key={t} value={t}>{NOME_TIPO[t]}</option>)}</select></Campo>
              <Campo rotulo="Prioridade"><select value={prioridade} onChange={(e) => setPrioridade(e.target.value as Prioridade)} className={CAMPO}>{PRIORIDADES.map((p) => <option key={p} value={p}>{NOME_PRIORIDADE[p]}</option>)}</select></Campo>
              <Campo rotulo="Responsável">
                <select value={responsavel} disabled={ocupado} onChange={(e) => { setResponsavel(e.target.value); mudar({ responsavel_id: Number(e.target.value) || null }); }} className={CAMPO}>
                  <option value="">Ninguém</option>
                  {equipe.map((a) => <option key={a.id} value={a.id}>{a.nome}</option>)}
                </select>
              </Campo>
            </div>
          )}
          <Campo rotulo="Motivo ou desfecho" ajuda="Obrigatório para concluir, encerrar ou mudar a triagem de um SOS.">
            <textarea rows={2} maxLength={1000} value={motivo} onChange={(e) => setMotivo(e.target.value)} className={CAMPO} />
          </Campo>
          {erro && <Recado tom="erro">{erro}</Recado>}
          <div className="flex flex-wrap gap-gutter-sm">
            {o.situacao === 'recebida' && <button type="button" disabled={ocupado} className={BOTAO.primario} onClick={() => mudar({ situacao: 'em_atendimento' })}>Iniciar atendimento</button>}
            {o.situacao === 'em_atendimento' && <button type="button" disabled={ocupado || !motivo.trim()} className={BOTAO.primario} onClick={() => mudar({ situacao: 'atendida' })}>Marcar como atendida</button>}
            {aberta(o) && (triagemMudou || !o.triagem_revisada) && (
              <button type="button" disabled={ocupado} className={BOTAO.secundario} onClick={() => mudar(triagemMudou ? { tipo, prioridade } : { confirmar_triagem: true })}>{triagemMudou ? 'Salvar triagem' : 'Confirmar triagem'}</button>
            )}
            {aberta(o) && o.proximas.map((id) => (
              <button key={id} type="button" disabled={ocupado || !motivo.trim()} className={BOTAO.secundario} onClick={() => mudar({ duplicada_de_id: id })}>É repetida de #{id}</button>
            ))}
            {aberta(o) && (!ehSos(o) || o.situacao === 'em_atendimento') && <button type="button" disabled={ocupado || !motivo.trim()} className={BOTAO.secundario} onClick={() => mudar({ situacao: 'encerrada' })}>Encerrar sem atender</button>}
            {!aberta(o) && <button type="button" disabled={ocupado} className={BOTAO.secundario} onClick={() => mudar({ situacao: 'recebida' })}>Reabrir</button>}
          </div>
        </div>
      )}
      <details>
        <summary className="font-headline text-label-md min-h-11 flex items-center cursor-pointer underline">Histórico</summary>
        <Historico entidade="ocorrencia" id={o.id} versao={o.versao} />
      </details>
    </article>
  );
}

function NovaOcorrencia({ onPronto }: { onPronto: () => void }) {
  const { ocupado, erro, feito, executar } = useAcao(onPronto);
  const enviar = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget;
    const d = Object.fromEntries(new FormData(form)) as Record<string, string>;
    const posicao = d.posicao.split(/[,;\s]+/).map(Number);
    const ok = await executar(() => registrarOcorrencia({
      tipo: d.tipo as TipoOcorrencia, descricao: d.descricao || undefined, pessoas: Number(d.pessoas) || undefined, contato: d.contato || undefined,
      endereco: d.endereco || undefined, ...(d.posicao.trim() ? { lat: posicao[0], lon: posicao[1] } : {}),
    }), 'Ocorrência registrada.');
    if (ok) form.reset();
  };
  return (
    <form onSubmit={enviar} className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
      <h2 className="font-headline text-title-lg">Registrar ocorrência (telefone ou rádio)</h2>
      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-gutter-md">
        <Campo rotulo="Tipo"><select name="tipo" className={CAMPO}>{TIPOS.map((t) => <option key={t} value={t}>{NOME_TIPO[t]}</option>)}</select></Campo>
        <Campo rotulo="Pessoas"><input name="pessoas" type="number" min="1" max="500" className={CAMPO} /></Campo>
        <Campo rotulo="Contato"><input name="contato" maxLength={120} className={CAMPO} /></Campo>
        <Campo rotulo="Endereço ou referência"><input name="endereco" maxLength={300} className={CAMPO} /></Campo>
        <Campo rotulo="Latitude, longitude"><input name="posicao" placeholder="-31.77, -52.34" pattern="\s*-?\d+(\.\d+)?[,;\s]+-?\d+(\.\d+)?\s*" title="Use ponto nos decimais e vírgula entre os dois números" className={CAMPO} /></Campo>
      </div>
      <Campo rotulo="O que está acontecendo"><textarea name="descricao" rows={2} maxLength={2000} className={CAMPO} /></Campo>
      <button type="submit" disabled={ocupado} className={`${BOTAO.primario} self-start`}>{ocupado ? 'Registrando…' : 'Registrar'}</button>
      {feito && <Recado tom="ok">{feito}</Recado>}
      {erro && <Recado tom="erro">{erro}</Recado>}
    </form>
  );
}
