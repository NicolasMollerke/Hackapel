import { useMemo } from 'react';

import { Esqueleto, ErroConexao, SemExecucao } from './components/Estados';
import { FilaValidacao } from './components/FilaValidacao';
import { Rodape } from './components/Rodape';
import { Sidebar } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { useCarregar } from './hooks/useCarregar';
import { useTela } from './hooks/useTela';
import { rodadaDoResumo } from './lib/resumo';
import { ROTULO_TELA } from './lib/telas';
import { getAvisos, getPainelResumo } from './services/api';
import { EmBreve } from './telas/EmBreve';
import { VisaoGeral } from './telas/VisaoGeral';

export default function App() {
  const tela = useTela();
  const resumo = useCarregar(getPainelResumo, []);
  const avisos = useCarregar(getAvisos, []);

  const ultimoAviso = useMemo(() => {
    const datas = (avisos.dados ?? []).map((a) => a.publicado_em).sort();
    return datas.length ? datas[datas.length - 1] : null;
  }, [avisos.dados]);

  const conteudo = () => {
    if (tela !== 'visao-geral' && tela !== 'validar-previsoes') return <EmBreve titulo={ROTULO_TELA[tela]} />;
    if (resumo.carregando && !resumo.dados) return <Esqueleto />;
    if (resumo.erro?.status === 404) return <SemExecucao onTentar={resumo.recarregar} />;
    if (resumo.erro || !resumo.dados) {
      return resumo.erro ? <ErroConexao erro={resumo.erro} onTentar={resumo.recarregar} /> : <Esqueleto />;
    }
    if (tela === 'validar-previsoes') {
      return (
        <>
          <h1 className="font-headline text-headline-lg text-light-on-surface">Validar previsões</h1>
          <FilaValidacao horizontes={resumo.dados.horizontes} rodadaEm={rodadaDoResumo(resumo.dados)} className="max-w-3xl" />
        </>
      );
    }
    return <VisaoGeral resumo={resumo.dados} />;
  };

  return (
    <div className="min-h-screen w-full bg-light-surface flex">
      <Sidebar atual={tela} pendentes={resumo.dados?.pendentes ?? null} ultimoAviso={ultimoAviso} />
      <div className="flex-1 min-w-0 flex flex-col justify-between">
        <TopBar execucao={resumo.dados?.execucao ?? null} />
        <main className="flex-1 p-gutter-xl flex flex-col gap-gutter-lg">{conteudo()}</main>
        <Rodape versaoModelo={resumo.dados?.versao_modelo ?? null} />
      </div>
    </div>
  );
}
