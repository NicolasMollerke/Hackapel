import { AvisoDique } from '../components/AvisoDique';
import { CartaoDomicilios } from '../components/CartaoDomicilios';
import { CartaoFaixa } from '../components/CartaoFaixa';
import { CartaoPendentes } from '../components/CartaoPendentes';
import { CartaoRegua } from '../components/CartaoRegua';
import { CartaoSaturacao } from '../components/CartaoSaturacao';
import { FilaValidacao } from '../components/FilaValidacao';
import { GraficoRegua } from '../components/GraficoRegua';
import { TabelaBairros } from '../components/TabelaBairros';
import { TabelaTempo } from '../components/TabelaTempo';
import { CLASSE_CARTAO } from '../components/Cartao';
import { useCarregar } from '../hooks/useCarregar';
import { rodadaDoResumo } from '../lib/resumo';
import {
  getAlertasTempo,
  getHistoricoRegua,
  getPrevisaoTempo,
  type HorizonteResumo,
  type PainelResumo,
} from '../services/api';

type Props = {
  resumo: PainelResumo;
  onRevisar?: (horizonte: HorizonteResumo) => void;
};

function Falha({ texto, className = '' }: { texto: string; className?: string }) {
  return <div className={`${CLASSE_CARTAO} ${className} font-body text-body-md text-light-on-surface-variant`}>{texto}</div>;
}

export function VisaoGeral({ resumo, onRevisar }: Props) {
  // `agora` é fixado quando o histórico chega (o gráfico não chama Date durante o render).
  const historico = useCarregar(
    async () => ({ leituras: await getHistoricoRegua(30), agora: new Date() }),
    [resumo.dados_execucao_id],
  );
  const tempo = useCarregar(
    () => Promise.all([getPrevisaoTempo(7), getAlertasTempo(7)]),
    [resumo.dados_execucao_id],
  );

  return (
    <>
      <div className="flex items-end justify-between gap-gutter-lg">
        <div className="flex flex-col gap-gutter-xs">
          <h1 className="font-headline text-headline-lg text-light-on-surface">Visão geral operacional</h1>
          <p className="font-body text-body-md text-light-on-surface-variant">
            Leitura da régua, faixa de persistência e impacto estimado nos cenários de dique antes da validação.
          </p>
        </div>
      </div>

      <AvisoDique aviso={resumo.aviso_dique} />

      <section aria-label="Indicadores principais" className="grid grid-cols-4 gap-gutter-lg">
        <CartaoRegua regua={resumo.regua} referencia={resumo.referencia_2024} />
        <CartaoFaixa horizontes={resumo.horizontes} />
        <CartaoDomicilios hoje={resumo.domicilios_hoje} referencia={resumo.referencia_2024} />
        <CartaoPendentes pendentes={resumo.pendentes} />
      </section>

      <section className="grid grid-cols-12 gap-gutter-lg items-stretch">
        {historico.erro ? (
          <Falha className="col-span-7" texto={`Não foi possível carregar o histórico da régua: ${historico.erro.message}`} />
        ) : historico.carregando || !historico.dados ? (
          <div className={`${CLASSE_CARTAO} col-span-7 h-80 animate-pulse`} aria-hidden="true" />
        ) : (
          <GraficoRegua
            leituras={historico.dados.leituras}
            agora={historico.dados.agora}
            horizontes={resumo.horizontes}
            referencia2024={resumo.referencia_2024.regua_m}
          />
        )}
        <FilaValidacao horizontes={resumo.horizontes} rodadaEm={rodadaDoResumo(resumo)} onRevisar={onRevisar} />
      </section>

      <section className="grid grid-cols-12 gap-gutter-lg items-start">
        <TabelaBairros atualizacao={resumo.pendentes} />
        <div className="col-span-6 flex flex-col gap-gutter-lg">
          {tempo.erro ? (
            <Falha texto={`Não foi possível carregar o tempo severo: ${tempo.erro.message}`} />
          ) : tempo.carregando || !tempo.dados ? (
            <div className={`${CLASSE_CARTAO} h-72 animate-pulse`} aria-hidden="true" />
          ) : (
            <TabelaTempo dias={tempo.dados[0]} alertas={tempo.dados[1]} />
          )}
          <CartaoSaturacao saturacao={resumo.saturacao} />
        </div>
      </section>
    </>
  );
}
