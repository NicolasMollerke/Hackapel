import { useCallback, useEffect, useMemo, useState } from 'react';

import { Esqueleto, ErroConexao, SemExecucao } from './components/Estados';
import { Rodape } from './components/Rodape';
import { Sidebar } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { useCarregar } from './hooks/useCarregar';
import { useTela } from './hooks/useTela';
import { ContextoAgente, guardarToken, lerToken, type Agente } from './lib/sessao';
import { EVENTO_SESSAO, getAvisos, getPainelResumo } from './services/api';
import { quemSou, sair } from './services/central';
import { AvisosPublicados } from './telas/AvisosPublicados';
import { Diques } from './telas/Diques';
import { Entrar } from './telas/Entrar';
import { MapaPublico } from './telas/MapaPublico';
import { MapaRisco } from './telas/MapaRisco';
import { Regua } from './telas/Regua';
import { Simulacoes } from './telas/Simulacoes';
import { TempoSevero } from './telas/TempoSevero';
import { ValidarPrevisoes } from './telas/ValidarPrevisoes';
import { VisaoGeral } from './telas/VisaoGeral';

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
      default:
        if (resumo.carregando && !resumo.dados) return <Esqueleto />;
        if (resumo.erro?.status === 404) return <SemExecucao onTentar={resumo.recarregar} />;
        if (resumo.erro) return <ErroConexao erro={resumo.erro} onTentar={resumo.recarregar} />;
        return resumo.dados ? <VisaoGeral resumo={resumo.dados} avisos={avisos.dados} /> : <Esqueleto />;
    }
  };

  return (
    <div className="min-h-screen w-full bg-light-surface flex">
      <Sidebar
        atual={tela}
        pendentes={resumo.dados?.pendentes ?? null}
        ultimoAviso={ultimoAviso}
        aberto={menuAberto}
        onFechar={fecharMenu}
      />
      <div className="flex-1 min-w-0 flex flex-col justify-between">
        <TopBar execucao={resumo.dados?.execucao ?? null} menuAberto={menuAberto} onMenu={() => setMenuAberto(true)} onSair={onSair} />
        <main className="flex-1 p-gutter-lg lg:p-gutter-xl flex flex-col gap-gutter-lg">{conteudo()}</main>
        <Rodape versaoModelo={resumo.dados?.versao_modelo ?? null} />
      </div>
    </div>
  );
}
