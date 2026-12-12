import { useCallback, useMemo, useState } from 'react';

import { Esqueleto, ErroConexao, SemExecucao } from './components/Estados';
import { FilaValidacao } from './components/FilaValidacao';
import { PainelRevisao } from './components/PainelRevisao';
import { Rodape } from './components/Rodape';
import { Sidebar } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { useCarregar } from './hooks/useCarregar';
import { useTela } from './hooks/useTela';
import { rodadaDoResumo } from './lib/resumo';
import { ROTULO_TELA } from './lib/telas';
import { getAvisos, getPainelResumo, type HorizonteResumo } from './services/api';
import { AvisosPublicados } from './telas/AvisosPublicados';
import { EmBreve } from './telas/EmBreve';
import { ReguaCanal } from './telas/ReguaCanal';
import { VisaoGeral } from './telas/VisaoGeral';

export default function App() {
  const tela = useTela();
  const resumo = useCarregar(getPainelResumo, []);
  const avisos = useCarregar(getAvisos, []);
  // Horizonte em revisão (o objeto vem sempre do resumo mais recente).
  const [revisando, setRevisando] = useState<number | null>(null);

  const ultimoAviso = useMemo(() => {
    const datas = (avisos.dados ?? []).map((a) => a.publicado_em).sort();
    return datas.length ? datas[datas.length - 1] : null;
  }, [avisos.dados]);

  const abrirRevisao = useCallback((h: HorizonteResumo) => setRevisando(h.horizonte_dias), []);
  const fecharRevisao = useCallback(() => setRevisando(null), []);
  const horizonteEmRevisao = resumo.dados?.horizontes.find((h) => h.horizonte_dias === revisando) ?? null;

  const conteudo = () => {
    if (tela === 'avisos-publicados') return <AvisosPublicados resumo={resumo.dados} avisos={avisos} />;
    if (tela === 'tempo-severo' || tela === 'historico') {
      return <EmBreve titulo={ROTULO_TELA[tela]} />;
    }
    if (tela === 'regua-canal') return <ReguaCanal onRegistrada={resumo.recarregar} />;
    if (resumo.carregando && !resumo.dados) return <Esqueleto />;
    if (resumo.erro?.status === 404) return <SemExecucao onTentar={resumo.recarregar} />;
    if (resumo.erro) return <ErroConexao erro={resumo.erro} onTentar={resumo.recarregar} />;
    if (!resumo.dados) return <Esqueleto />;
    if (tela === 'validar-previsoes') {
      return (
        <>
          <div className="flex flex-col gap-gutter-xs">
            <h1 className="font-headline text-headline-lg text-light-on-surface">Validar previsões</h1>
            <p className="font-body text-body-md text-light-on-surface-variant">
              Cada previsão (horizonte e cenário do dique) é aprovada, ajustada ou rejeitada sozinha.
            </p>
          </div>
          <FilaValidacao
            horizontes={resumo.dados.horizontes}
            rodadaEm={rodadaDoResumo(resumo.dados)}
            onRevisar={abrirRevisao}
            className="max-w-3xl"
          />
        </>
      );
    }
    return <VisaoGeral resumo={resumo.dados} onRevisar={abrirRevisao} />;
  };

  return (
    <div className="min-h-screen w-full bg-light-surface flex">
      <Sidebar atual={tela} pendentes={resumo.dados?.pendentes ?? null} ultimoAviso={ultimoAviso} />
      <div className="flex-1 min-w-0 flex flex-col justify-between">
        <TopBar execucao={resumo.dados?.execucao ?? null} />
        <main className="flex-1 p-gutter-xl flex flex-col gap-gutter-lg">{conteudo()}</main>
        <Rodape versaoModelo={resumo.dados?.versao_modelo ?? null} />
      </div>
      {horizonteEmRevisao && (
        <PainelRevisao
          key={horizonteEmRevisao.horizonte_dias}
          horizonte={horizonteEmRevisao}
          onFechar={fecharRevisao}
          onRevisada={resumo.recarregar}
        />
      )}
    </div>
  );
}
