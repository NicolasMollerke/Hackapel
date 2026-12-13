import { Glossario } from '../components/Ajuda';
import { AvisoDique } from '../components/AvisoDique';
import { CLASSE_CARTAO } from '../components/Cartao';
import { CartaoFaixa } from '../components/CartaoFaixa';
import { CartaoImpacto } from '../components/CartaoImpacto';
import { CartoesOperacoes } from '../components/CartaoOperacoes';
import { CartaoPendentes } from '../components/CartaoPendentes';
import { CartaoRegua } from '../components/CartaoRegua';
import { CartaoSaturacao } from '../components/CartaoSaturacao';
import { FilaValidacao } from '../components/FilaValidacao';
import { FiltroPrevisao } from '../components/FiltroPrevisao';
import { GraficoNivel } from '../components/GraficoNivel';
import { Mapa } from '../components/Mapa';
import { PrecisaDeVoce } from '../components/PrecisaDeVoce';
import { TabelaBairros } from '../components/TabelaBairros';
import { TabelaTempo } from '../components/TabelaTempo';
import { Cabecalho, Carga, Recado, Selo } from '../components/ui';
import { useAgora } from '../hooks/useAgora';
import { useCarregar } from '../hooks/useCarregar';
import { useRodada } from '../hooks/useRodada';
import { useSelecao } from '../hooks/useSelecao';
import { situacaoDoAviso } from '../lib/avisos';
import { EXPLICACAO_CENARIO, rotuloCenario, rotuloHoras } from '../lib/cenarios';
import { fmtDataHora, fmtInteiro } from '../lib/formato';
import { rodadaDoResumo } from '../lib/resumo';
import { semJargao } from '../lib/situacao';
import { CLASSE_ACAO, CLASSE_STATUS, NOME_ACAO, NOME_STATUS } from '../lib/risco';
import { getAlertasTempo, getAreasPrevisao, getHistoricoRegua, getPrevisaoTempo, type Aviso, type PainelResumo } from '../services/api';
import { getVariacoes } from '../services/monitoramento';
import type { ResumoOperacoes } from '../services/operacoes';

type Props = { resumo: PainelResumo; avisos: Aviso[] | null; operacoes: ResumoOperacoes | null; rodadaAntigaH: number };

export function VisaoGeral({ resumo, avisos, operacoes, rodadaAntigaH }: Props) {
  const agora = useAgora();
  const { horas, cenario } = useSelecao();
  const carga = useRodada(resumo.dados_execucao_id);
  const rodada = carga.dados?.rodada ?? null;
  const referencia = rodada?.execucao.referencia ?? resumo.regua_previsao.referencia;
  const horizonte = rodada?.horizontes.find((h) => h.horizonte_horas === horas) ?? rodada?.horizontes[0] ?? null;
  const previsaoId = cenario === 'G' ? null : (horizonte?.cenarios[cenario]?.previsao_id ?? null);
  const status = horizonte?.cenarios[cenario]?.status;

  const mapa = useCarregar(() => (previsaoId ? getAreasPrevisao(previsaoId) : Promise.resolve(null)), [previsaoId]);
  const historico = useCarregar(
    () => (referencia ? Promise.all([getHistoricoRegua(10, referencia), getVariacoes(referencia)]) : Promise.resolve(null)),
    [referencia, resumo.dados_execucao_id],
  );
  const tempo = useCarregar(() => Promise.all([getPrevisaoTempo(7), getAlertasTempo(7)]), [resumo.dados_execucao_id]);

  const emVigor = (avisos ?? []).filter((a) => !a.rascunho && situacaoDoAviso(a) === 'em_vigor');
  const idade = rodada ? (agora.getTime() - Date.parse(rodada.execucao.iniciada_em)) / 3_600_000 : 0;
  const antiga = !!rodada && rodada.execucao.id !== resumo.dados_execucao_id;
  const variacao = historico.dados?.[1].variacoes.find((v) => v.horas === 24)?.variacao_m ?? null;

  return (
    <>
      <Cabecalho titulo="Visão geral" texto="O que pede uma ação sua vem primeiro. Depois, o nível do canal e o impacto em cada cenário dos diques." />
      <PrecisaDeVoce pendentes={resumo.pendentes} operacoes={operacoes} avisos={avisos} />

      {antiga && <Recado tom="atencao">Você está vendo uma rodada anterior, de {fmtDataHora(rodada.execucao.iniciada_em)}. Fila, bairros e tempo severo abaixo são da mais recente.</Recado>}
      {!antiga && idade > rodadaAntigaH && (
        <Recado tom="atencao">A última rodada com sucesso tem {fmtInteiro(idade)} horas, de {fmtDataHora(rodada?.execucao.iniciada_em)}. Confira os prazos antes de decidir.</Recado>
      )}
      <AvisoDique aviso={resumo.aviso_dique} />

      <div className="flex flex-wrap items-end justify-between gap-gutter-md pt-gutter-md">
        <span className="flex flex-wrap items-center gap-gutter-sm">
          <h2 className="font-headline text-headline-md text-light-on-surface">Previsão do canal</h2>
          <Glossario />
        </span>
        {carga.dados && <div className="flex flex-wrap items-center gap-gutter-sm"><FiltroPrevisao rodadas={carga.dados.rodadas} rodada={rodada} /></div>}
      </div>
      <Carga carga={carga} altura="h-96">
        {rodada && horizonte && (
          <>
            <section aria-label="Indicadores principais" className="grid sm:grid-cols-2 xl:grid-cols-4 gap-gutter-lg">
              <CartaoRegua regua={resumo.regua} variacao24h={variacao} referencia={resumo.referencia_2024} />
              <CartaoFaixa horizonte={horizonte} cota={rodada.cota_atencao_m} />
              <CartaoImpacto horizonte={horizonte} cenario={cenario} domicilios2024={resumo.referencia_2024.domicilios} />
              <CartaoPendentes pendentes={resumo.pendentes} />
            </section>

            {horizonte.confiabilidade && (
              <Recado tom={horizonte.horizonte_horas >= 72 ? 'atencao' : 'info'}>
                Confiança em {rotuloHoras(horizonte.horizonte_horas)}: {semJargao(horizonte.confiabilidade)}.
                {horizonte.cobertura_em_cheia !== null && ` Em cheias, o nível ficou dentro da faixa em ${fmtInteiro(horizonte.cobertura_em_cheia * 100)}% dos testes.`}
              </Recado>
            )}

            <section className="grid lg:grid-cols-12 gap-gutter-lg items-stretch">
              <article className={`${CLASSE_CARTAO} lg:col-span-7 flex flex-col gap-gutter-sm`}>
                <header className="flex flex-wrap items-center justify-between gap-gutter-sm">
                  <h2 className="font-headline text-title-lg text-light-on-surface">
                    {rotuloHoras(horizonte.horizonte_horas)} · {rotuloCenario(cenario)}
                  </h2>
                  {status && cenario !== 'G' && <Selo className={CLASSE_STATUS[status]}>{NOME_STATUS[status]}</Selo>}
                </header>
                <p className="font-body text-body-md text-light-on-surface-variant">{EXPLICACAO_CENARIO[cenario]}</p>
                {cenario !== 'G' && (
                  <div className="h-[420px] rounded-md overflow-hidden border border-light-outline-variant"><Mapa areas={mapa.dados} /></div>
                )}
                {mapa.dados?.features.length === 0 && <p className="font-body text-label-md">Nenhuma área alagada neste cenário e prazo.</p>}
                {mapa.erro && <Recado tom="erro">Mapa: {mapa.erro.message}</Recado>}
                <a href="#mapa-de-risco" className="font-headline text-label-md text-light-primary underline self-start min-h-11 inline-flex items-center">Abrir no mapa de risco</a>
              </article>

              <div className="lg:col-span-5 flex flex-col gap-gutter-lg">
                <article className={`${CLASSE_CARTAO} flex flex-col gap-gutter-sm`}>
                  <h2 className="font-headline text-title-lg text-light-on-surface">Canal São Gonçalo, régua {referencia ?? 'não informada'}</h2>
                  {historico.erro && <Recado tom="erro">{historico.erro.message}</Recado>}
                  <GraficoNivel
                    leituras={historico.dados?.[0] ?? []}
                    horizontes={rodada.horizontes}
                    marcado={horizonte.horizonte_horas}
                    linhas={rodada.cota_atencao_m === null ? [] : [{ valor: rodada.cota_atencao_m, rotulo: 'cota de atenção usada pelo modelo' }]}
                  />
                </article>
                {operacoes && <div className="grid sm:grid-cols-2 gap-gutter-lg"><CartoesOperacoes r={operacoes} /></div>}
                <article className={`${CLASSE_CARTAO} flex flex-col gap-gutter-sm`}>
                  <h2 className="font-headline text-title-lg text-light-on-surface">Avisos em vigor ({emVigor.length})</h2>
                  {emVigor.length === 0 && <p className="font-body text-body-md text-light-on-surface-variant">Nenhum aviso no app agora.</p>}
                  <ul className="divide-y divide-light-surface-variant">
                    {emVigor.slice(0, 4).map((a) => (
                      <li key={a.id} className="py-gutter-sm flex items-center justify-between gap-gutter-sm">
                        <a href="#avisos-publicados" className="font-body text-body-md underline min-w-0">{a.titulo}</a>
                        {a.acao_mais_grave && <Selo className={CLASSE_ACAO[a.acao_mais_grave]}>{NOME_ACAO[a.acao_mais_grave]}</Selo>}
                      </li>
                    ))}
                  </ul>
                </article>
              </div>
            </section>
          </>
        )}
      </Carga>

      <section className="grid lg:grid-cols-12 gap-gutter-lg items-start">
        <FilaValidacao horizontes={resumo.horizontes} rodadaEm={rodadaDoResumo(resumo)} className="lg:col-span-6" />
        <TabelaBairros horizontes={resumo.horizontes} rodadaEm={rodadaDoResumo(resumo)} />
        <div className="lg:col-span-7 min-w-0">
          <Carga carga={tempo}>{tempo.dados && <TabelaTempo dias={tempo.dados[0]} alertas={tempo.dados[1]} />}</Carga>
        </div>
        <div className="lg:col-span-5"><CartaoSaturacao saturacao={resumo.saturacao} /></div>
      </section>
    </>
  );
}
