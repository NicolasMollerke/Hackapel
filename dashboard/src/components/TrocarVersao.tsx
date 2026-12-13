import { useEffect, useRef, useState } from 'react';

import { useAcao } from '../hooks/useAcao';
import { BOTAO, CAMPO } from '../lib/estilos';
import { trocarModelo } from '../services/aprendizado';
import { CLASSE_CARTAO } from './Cartao';
import { Campo, Recado } from './ui';

type Acao = 'promover' | 'reverter';
const TEXTO: Record<Acao, { botao: string; pergunta: string; confirma: string; feito: string }> = {
  promover: { botao: 'Promover o candidato', pergunta: 'Promover o candidato? Ele passa a ser o modelo da central na próxima rodada. O atual fica guardado e dá para voltar.', confirma: 'Sim, promover', feito: 'Candidato promovido. Vale a partir da próxima rodada.' },
  reverter: { botao: 'Voltar à versão anterior', pergunta: 'Voltar à versão anterior? Ela passa a ser o modelo da central na próxima rodada.', confirma: 'Sim, voltar', feito: 'Versão anterior de volta. Vale a partir da próxima rodada.' },
};

/** Promover e reverter: dois botões, com confirmação e justificativa. Quem trocou e por quê fica no Histórico. */
export function TrocarVersao({ impedePromover, impedeReverter, onMudou }: { impedePromover: string | null; impedeReverter: string | null; onMudou: () => void }) {
  const { ocupado, erro, feito, executar } = useAcao(onMudou);
  const [acao, setAcao] = useState<Acao | null>(null);
  const [motivo, setMotivo] = useState('');
  const campo = useRef<HTMLTextAreaElement>(null);
  const origem = useRef<HTMLButtonElement | null>(null);
  useEffect(() => { if (acao) campo.current?.focus(); }, [acao]);
  const fechar = () => {
    setAcao(null);
    setMotivo('');
    origem.current?.focus();
  };
  const impede: Record<Acao, string | null> = { promover: impedePromover, reverter: impedeReverter };
  return (
    <div className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
      <div className="grid md:grid-cols-2 gap-gutter-md">
        {(['promover', 'reverter'] as const).map((a) => (
          <div key={a} className="flex flex-col items-start gap-gutter-xs">
            <button type="button" aria-describedby={`impede-${a}`} aria-expanded={acao === a} disabled={ocupado || !!impede[a]} className={a === 'promover' ? BOTAO.primario : BOTAO.secundario}
              onClick={(e) => { origem.current = e.currentTarget; setAcao(a); }}>{TEXTO[a].botao}</button>
            <span id={`impede-${a}`} className="font-body text-body-md text-light-on-surface-variant">{impede[a]}</span>
          </div>
        ))}
      </div>
      {acao && (
        <div role="group" aria-label={TEXTO[acao].botao} className="flex flex-col gap-gutter-sm border-t border-light-outline-variant pt-gutter-md" onKeyDown={(e) => e.key === 'Escape' && fechar()}>
          <p className="font-body text-body-md"><strong>{TEXTO[acao].pergunta}</strong></p>
          <Campo rotulo="Justificativa (obrigatória)" ajuda="Fica no Histórico com o seu nome."><textarea ref={campo} rows={2} value={motivo} maxLength={500} onChange={(e) => setMotivo(e.target.value)} className={CAMPO} /></Campo>
          <div className="flex flex-wrap gap-gutter-sm">
            <button type="button" disabled={ocupado || motivo.trim().length < 3} className={BOTAO.primario} onClick={() => void executar(() => trocarModelo(acao, motivo.trim()), TEXTO[acao].feito).then((ok) => ok && fechar())}>{TEXTO[acao].confirma}</button>
            <button type="button" disabled={ocupado} className={BOTAO.secundario} onClick={fechar}>Cancelar</button>
          </div>
        </div>
      )}
      {feito && <Recado tom="ok">{feito}</Recado>}
      {erro && <Recado tom="erro">{erro}</Recado>}
    </div>
  );
}
