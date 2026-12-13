import { Fragment, useCallback, useEffect, useMemo, useState } from 'react';

import { AlertaRodada } from './components/AlertaRodada';
import { Esqueleto, ErroConexao, SemExecucao } from './components/Estados';
import { Faixas } from './components/Faixas';
import { Rodape } from './components/Rodape';
import { Sidebar } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { useCarregar } from './hooks/useCarregar';
import { useAtualizar, useNovidades } from './hooks/useNovidades';
import { selecionar } from './hooks/useSelecao';
import { useTela } from './hooks/useTela';
import { ContextoAgente, guardarToken, lerToken, type Agente } from './lib/sessao';
import { rodadaDoResumo } from './lib/resumo';
import type { Tela } from './lib/telas';
import { EVENTO_SESSAO, getAvisos, getPainelResumo } from './services/api';
import { quemSou, sair } from './services/central';
import { getConfiguracoes, getResumoOperacoes } from './services/operacoes';
import { Abrigos } from './telas/Abrigos';
import { Aprendizado } from './telas/Aprendizado';
import { AvisosPublicados } from './telas/AvisosPublicados';
import { Diques } from './telas/Diques';
import { Entrar } from './telas/Entrar';
import { HistoricoGeral } from './telas/HistoricoGeral';
import { MapaPublico } from './telas/MapaPublico';
import { MapaRisco } from './telas/MapaRisco';
import { Ocorrencias } from './telas/Ocorrencias';
import { Regua } from './telas/Regua';
import { Simulacoes } from './telas/Simulacoes';
import { Agentes, Configuracoes } from './telas/Sistema';
import { TempoSevero } from './telas/TempoSevero';
import { ValidarPrevisoes } from './telas/ValidarPrevisoes';
import { VisaoGeral } from './telas/VisaoGeral';

/** Telas que não mostram uma rodada ou que se atualizam sozinhas. */
const SEM_RODADA: Tela[] = ['visao-geral', 'aprendizado', 'ocorrencias', 'abrigos', 'historico', 'agentes', 'configuracoes', 'diques'];

/** Sem sessão, só a tela de entrada. A API recusa qualquer rota interna sem ela. */
export default function App() {
  const [agente, setAgente] = useState<Agente | null>(null);
  const [conferindo, setConferindo] = useState(() => lerToken() !== null);
  const [encerrada, setEncerrada] = useState(false);

  useEffect(() => {
    const encerrar = () => {
      guardarToken(null);
      setAgente(null);
      setEncerrada(true);
    };
    window.addEventListener(EVENTO_SESSAO, encerrar);
    if (lerToken()) {
      quemSou()
        .then(setAgente)
        .catch(() => {}) // 401 dispara EVENTO_SESSAO; sem conexão, a tela de entrada avisa
        .finally(() => setConferindo(false));
    }
    return () => window.removeEventListener(EVENTO_SESSAO, encerrar);
  }, []);

  const deixar = useCallback(() => {
    void sair().catch(() => {});
    guardarToken(null);
    setEncerrada(false);
    setAgente(null);
  }, []);

  if (conferindo) return <main className="min-h-screen bg-light-surface p-gutter-xl"><Esqueleto /></main>;
  if (!agente) return <Entrar onEntrar={setAgente} encerrada={encerrada} />;
  return (
    <ContextoAgente value={agente}>
      <Central onSair={deixar} />
    </ContextoAgente>
  );
}

function Central({ onSair }: { onSair: () => void }) {
  const tela = useTela();
  const resumo = useCarregar(getPainelResumo, []);
  const avisos = useCarregar(getAvisos, []);
  const operacoes = useCarregar(getResumoOperacoes, []);
  const config = useCarregar(getConfiguracoes, []);
  const rodadaAntigaH = config.dados?.find((c) => c.chave === 'rodada_antiga_h')?.valor ?? 24;
  const novidades = useNovidades(config.dados?.find((c) => c.chave === 'atualizacao_s')?.valor ?? 60);
  useAtualizar(resumo.recarregar);
  useAtualizar(avisos.recarregar);
  useAtualizar(operacoes.recarregar);

  // A rodada que esta tela mostra. Chegando outra, a tela fica como está e a faixa oferece abrir a nova.
  const ultima = novidades.dados?.execucao_id ?? null;
  const [vista, setVista] = useState({ tela, rodada: ultima, geracao: 0 });
  if (vista.tela !== tela || (vista.rodada === null && ultima !== null)) setVista({ ...vista, tela, rodada: ultima });
  const rodadaNova = ultima !== vista.rodada && !SEM_RODADA.includes(tela);
  const abrirNova = () => {
    selecionar({ rodada: null });
    setVista({ tela, rodada: ultima, geracao: vista.geracao + 1 });
  };
  const [menuAberto, setMenuAberto] = useState(false);
  const fecharMenu = useCallback(() => setMenuAberto(false), []);

  const ultimoAviso = useMemo(() => {
    const datas = (avisos.dados ?? []).filter((a) => !a.rascunho).map((a) => a.publicado_em).sort();
    return datas.length ? datas[datas.length - 1] : null;
  }, [avisos.dados]);

  const conteudo = () => {
    switch (tela) {
      case 'avisos-publicados':
        return <AvisosPublicados resumo={resumo.dados} avisos={avisos} />;
      case 'validar-previsoes':
        return <ValidarPrevisoes onRevisada={resumo.recarregar} />;
      case 'mapa-publico':
        return <MapaPublico />;
      case 'mapa-de-risco':
        return <MapaRisco />;
      case 'regua-do-canal':
        return <Regua />;
      case 'diques':
        return <Diques />;
      case 'tempo-severo':
        return <TempoSevero />;
      case 'simulacoes':
        return <Simulacoes />;
      case 'aprendizado':
        return <Aprendizado novidades={novidades} />;
      case 'ocorrencias':
        return <Ocorrencias onMudou={operacoes.recarregar} />;
      case 'abrigos':
        return <Abrigos onMudou={operacoes.recarregar} />;
      case 'historico':
        return <HistoricoGeral />;
      case 'agentes':
        return <Agentes />;
      case 'configuracoes':
        return <Configuracoes onMudou={config.recarregar} />;
      default:
        if (resumo.carregando && !resumo.dados) return <Esqueleto />;
        if (resumo.erro?.status === 404) return <SemExecucao onTentar={resumo.recarregar} />;
        if (resumo.erro && !resumo.dados) return <ErroConexao erro={resumo.erro} onTentar={resumo.recarregar} />;
        return resumo.dados ? <VisaoGeral resumo={resumo.dados} avisos={avisos.dados} operacoes={operacoes.dados} rodadaAntigaH={rodadaAntigaH} /> : <Esqueleto />;
    }
  };

  return (
    <div className="min-h-screen w-full bg-light-surface flex">
      <Sidebar
        atual={tela}
        contagens={{ 'validar-previsoes': resumo.dados?.pendentes, ocorrencias: operacoes.dados?.sos_abertos }}
        ultimoAviso={ultimoAviso}
        aberto={menuAberto}
        onFechar={fecharMenu}
      />
      <div className="flex-1 min-w-0 flex flex-col justify-between">
        <TopBar execucao={resumo.dados?.execucao ?? null} menuAberto={menuAberto} onMenu={() => setMenuAberto(true)} onSair={onSair} />
        <main className="flex-1 p-gutter-lg lg:p-gutter-xl flex flex-col gap-gutter-lg">
          <Faixas novidades={novidades} rodadaNova={rodadaNova} onAbrirRodada={abrirNova} />
          {resumo.dados && (
            <AlertaRodada
              execucao={resumo.dados.execucao} rodadaEm={rodadaDoResumo(resumo.dados)} rodando={novidades.dados?.tarefa?.situacao === 'em_andamento'}
              onPedida={novidades.conferir}
            />
          )}
          <Fragment key={vista.geracao}>{conteudo()}</Fragment>
        </main>
        <Rodape versaoModelo={resumo.dados?.versao_modelo ?? null} />
      </div>
    </div>
  );
}
