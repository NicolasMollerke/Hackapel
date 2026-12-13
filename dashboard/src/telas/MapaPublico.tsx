import { useState, type FormEvent } from 'react';

import { CLASSE_CARTAO } from '../components/Cartao';
import { Mapa } from '../components/Mapa';
import { Cabecalho, Campo, Carga, Recado, Selo, Vazio } from '../components/ui';
import { useAgora } from '../hooks/useAgora';
import { useCarregar } from '../hooks/useCarregar';
import { rotuloCenario, rotuloHoras } from '../lib/cenarios';
import { BOTAO, CAMPO, TD, TH } from '../lib/estilos';
import { fmtDataHora, fmtInteiro, fmtMetros } from '../lib/formato';
import { pode, useAgente } from '../lib/sessao';
import { ErroApi, getAreasPrevisao, getPrevisao, type Previsao } from '../services/api';
import { getPrevisoesAprovadas, getPublicacoes, publicarMapa, retirarMapa, type Publicacao } from '../services/central';

const ESTADO: Record<Publicacao['estado'], string> = { publicada: 'No ar', substituida: 'Substituída', retirada: 'Retirada' };
const rotulo = (p: Previsao) => `#${p.id} · ${rotuloHoras(p.horizonte_horas)} · ${rotuloCenario(p.cenario)} · ${fmtMetros(p.nivel_canal_m)}`;

/** O mapa que a população vê. Publicar é uma decisão própria, separada da revisão. */
export function MapaPublico() {
  const agente = useAgente();
  const agora = useAgora();
  const carga = useCarregar(() => Promise.all([getPublicacoes(), getPrevisoesAprovadas()]), []);
  const [publicacoes, aprovadas] = carga.dados ?? [[], []];
  const ativa = publicacoes.find((p) => p.estado === 'publicada') ?? null;
  const vigente = ativa && new Date(ativa.valida_ate) > agora ? ativa : null;

  const [escolhida, setEscolhida] = useState<number | null>(null);
  const candidata = aprovadas.find((p) => p.id === escolhida) ?? null;
  const naTela = candidata?.id ?? vigente?.previsao_id ?? null;
  const mapa = useCarregar(
    () => (naTela === null ? Promise.resolve(null) : Promise.all([getAreasPrevisao(naTela), getPrevisao(naTela)])),
    [naTela],
  );

  const [justificativa, setJustificativa] = useState('');
  const [validade, setValidade] = useState('24');
  const [conferido, setConferido] = useState(false);
  const [retirando, setRetirando] = useState(false);
  const [encerrarAvisos, setEncerrarAvisos] = useState(true);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [feito, setFeito] = useState<string | null>(null);

  const antiga = !!candidata?.alvo_em && agora.getTime() - new Date(candidata.alvo_em).getTime() > 86_400_000;

  const executar = async (acao: () => Promise<unknown>, mensagem: string) => {
    setOcupado(true);
    setErro(null);
    setFeito(null);
    try {
      await acao();
      setFeito(mensagem);
      setJustificativa('');
      setConferido(false);
      setRetirando(false);
      setEscolhida(null);
      carga.recarregar();
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.message : String(falha));
    } finally {
      setOcupado(false);
    }
  };
  const publicar = (e: FormEvent) => {
    e.preventDefault();
    if (!candidata) return;
    void executar(
      () => publicarMapa({ previsao_id: candidata.id, justificativa, validade_horas: Number(validade), aceitar_antiga: antiga }),
      'Mapa publicado. É o que o app mostra agora.',
    );
  };

  return (
    <>
      <Cabecalho titulo="Mapa público" texto="O app da população mostra só a previsão publicada aqui, até o fim da validade. Sem publicação, o app diz que não há mapa." />
      {feito && <Recado tom="ok">{feito}</Recado>}
      {erro && <Recado tom="erro">{erro}</Recado>}
      <Carga carga={carga} altura="h-96">
        <div className="grid lg:grid-cols-12 gap-gutter-lg items-start">
          <section className="lg:col-span-7 flex flex-col gap-gutter-md">
            <div className={`${CLASSE_CARTAO} flex flex-col gap-gutter-sm`}>
              <h2 className="font-headline text-title-lg">{candidata ? 'Prévia do que será publicado' : 'No ar agora'}</h2>
              {naTela === null ? (
                <p className="font-body text-body-md text-light-on-surface-variant">
                  {ativa ? `A publicação #${ativa.id} venceu em ${fmtDataHora(ativa.valida_ate)}.` : 'Nenhum mapa publicado.'} O app mostra “sem mapa publicado”.
                </p>
              ) : (
                <>
                  <p className="font-body text-body-md text-light-on-surface">
                    {candidata ? rotulo(candidata) : mapa.dados && rotulo(mapa.dados[1])}
                    {!candidata && vigente && ` · vale até ${fmtDataHora(vigente.valida_ate)}`}
                  </p>
                  <div className="h-96 rounded-md overflow-hidden border border-light-outline-variant"><Mapa areas={mapa.dados?.[0]} /></div>
                  {mapa.erro && <Recado tom="erro">Mapa: {mapa.erro.message}</Recado>}
                  {mapa.dados?.[0].features.length === 0 && <Recado>Esta previsão não tem área alagada. O app mostra o mapa sem manchas.</Recado>}
                </>
              )}
              {vigente && !candidata && pode(agente, 'publicacao') && (
                retirando ? (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      void executar(() => retirarMapa(vigente.id, justificativa, encerrarAvisos), 'Mapa retirado do app.');
                    }}
                    className="flex flex-col gap-gutter-sm border-t border-light-surface-variant pt-gutter-md"
                  >
                    <Campo rotulo="Motivo da retirada">
                      <textarea required minLength={3} rows={2} value={justificativa} onChange={(e) => setJustificativa(e.target.value)} className={CAMPO} />
                    </Campo>
                    <label className="inline-flex items-center gap-gutter-sm font-body text-body-md min-h-11">
                      <input type="checkbox" checked={encerrarAvisos} onChange={(e) => setEncerrarAvisos(e.target.checked)} />
                      Encerrar também os avisos ligados a esta previsão
                    </label>
                    <div className="flex gap-gutter-sm">
                      <button type="submit" disabled={ocupado} className={BOTAO.perigo}>Retirar do app</button>
                      <button type="button" onClick={() => setRetirando(false)} className={BOTAO.secundario}>Cancelar</button>
                    </div>
                  </form>
                ) : (
                  <button type="button" onClick={() => setRetirando(true)} className={`${BOTAO.secundario} self-start`}>Retirar do app</button>
                )
              )}
            </div>
          </section>

          <section className={`${CLASSE_CARTAO} lg:col-span-5 flex flex-col gap-gutter-md`}>
            <h2 className="font-headline text-title-lg">Publicar uma previsão aprovada</h2>
            {aprovadas.length === 0 ? (
              <p className="font-body text-body-md text-light-on-surface-variant">
                Nenhuma previsão aprovada ainda. Comece em <a href="#validar-previsoes" className="underline">Validar previsões</a>.
              </p>
            ) : !pode(agente, 'publicacao') ? (
              <Recado>Seu perfil não publica. Entre com um perfil de publicação.</Recado>
            ) : (
              <form onSubmit={publicar} className="flex flex-col gap-gutter-md">
                <Campo rotulo="Previsão">
                  <select required value={escolhida ?? ''} onChange={(e) => { setEscolhida(Number(e.target.value) || null); setConferido(false); }} className={CAMPO}>
                    <option value="">Escolha…</option>
                    {aprovadas.map((p) => <option key={p.id} value={p.id}>{rotulo(p)}{p.previsao_origem_id ? ' (ajustada)' : ''}</option>)}
                  </select>
                </Campo>
                {candidata && (
                  <>
                    <p className="font-body text-body-md text-light-on-surface-variant">
                      Prevista para {fmtDataHora(candidata.alvo_em)}, com {fmtInteiro(candidata.domicilios_atingidos)} domicílios atingidos.
                    </p>
                    {antiga && <Recado tom="atencao">O horário previsto já passou há mais de um dia.</Recado>}
                    <Campo rotulo="Validade">
                      <select value={validade} onChange={(e) => setValidade(e.target.value)} className={CAMPO}>
                        {[6, 12, 24, 48, 72].map((h) => <option key={h} value={h}>{h} horas</option>)}
                      </select>
                    </Campo>
                    <Campo rotulo="Justificativa">
                      <textarea required minLength={3} rows={3} value={justificativa} onChange={(e) => setJustificativa(e.target.value)} className={CAMPO} />
                    </Campo>
                    <label className="inline-flex items-start gap-gutter-sm font-body text-body-md min-h-11">
                      <input type="checkbox" checked={conferido} onChange={(e) => setConferido(e.target.checked)} className="mt-1.5" />
                      Conferi a prévia. {vigente ? 'Ela substitui o mapa que está no ar.' : 'Ela passa a aparecer no app.'}
                    </label>
                    <button type="submit" disabled={!conferido || ocupado} className={BOTAO.primario}>{ocupado ? 'Publicando…' : 'Publicar no app'}</button>
                  </>
                )}
              </form>
            )}
          </section>
        </div>

        {publicacoes.length === 0 ? (
          <Vazio icone="history" titulo="Nenhuma publicação até agora" />
        ) : (
          <section className={`${CLASSE_CARTAO} overflow-x-auto`}>
            <h2 className="font-headline text-title-lg pb-gutter-sm">Histórico de publicações</h2>
            <table className="w-full border-collapse min-w-[760px]">
              <thead>
                <tr className="border-b border-light-outline-variant">
                  {['Publicada', 'Previsão', 'Por', 'Justificativa', 'Situação'].map((c) => <th key={c} className={TH}>{c}</th>)}
                </tr>
              </thead>
              <tbody className="divide-y divide-light-surface-variant">
                {publicacoes.map((p) => (
                  <tr key={p.id}>
                    <td className={`${TD} whitespace-nowrap`}>{fmtDataHora(p.publicada_em)}</td>
                    <td className={TD}>#{p.previsao_id}</td>
                    <td className={TD}>{p.agente_nome}</td>
                    <td className={TD}>{p.justificativa}</td>
                    <td className={TD}>
                      {p.id === vigente?.id ? (
                        <Selo className="bg-risk-normal-container text-on-risk-normal-container">No ar até {fmtDataHora(p.valida_ate)}</Selo>
                      ) : p.estado === 'publicada' ? (
                        `Venceu em ${fmtDataHora(p.valida_ate)}`
                      ) : (
                        `${ESTADO[p.estado]} em ${fmtDataHora(p.encerrada_em)} por ${p.encerrada_por}: ${p.motivo_encerramento}`
                      )}
                    </td>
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
