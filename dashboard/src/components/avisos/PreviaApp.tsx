import { ESTILO_NIVEL, NIVEIS, listaDeNomes } from '../../lib/avisos';
import { fmtHora, fmtNivel } from '../../lib/formato';
import { useAgora } from '../../hooks/useAgora';
import type { Acao } from '../../services/api';
import { BOTAO } from '../../lib/estilos';
import { tocarSomDeTeste } from '../../lib/som';
import { CLASSE_CARTAO } from '../Cartao';

type Props = {
  acao: Acao;
  titulo: string;
  mensagem: string;
  orientacoes: string[];
  areas: string[];
  regua: string | null;
};

/** Como o aviso aparece na aba Avisos do app. */
export function PreviaApp({ acao, titulo, mensagem, orientacoes, areas, regua }: Props) {
  const estilo = ESTILO_NIVEL[acao];
  const agora = useAgora();
  const rotulo = NIVEIS.find((n) => n.acao === acao)?.rotulo;
  return (
    <article className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
      <header className="flex items-center justify-between gap-gutter-sm">
        <h2 className="font-headline text-title-lg text-light-on-surface">Prévia no aplicativo</h2>
        <span className="px-gutter-sm py-gutter-xs rounded-full bg-light-surface-container text-light-primary font-headline text-label-sm">
          Aba Avisos
        </span>
      </header>

      <div className="rounded-md border border-light-outline bg-light-surface p-gutter-md flex flex-col gap-gutter-md">
        <div className="flex items-center justify-between gap-gutter-sm border-b border-light-outline-variant pb-gutter-sm">
          <span className="font-headline text-label-md text-light-primary">Defesa Civil Pelotas</span>
          <span className="font-mono text-label-sm text-light-on-surface-variant tabular-nums">Agora · {fmtHora(agora.toISOString())}</span>
        </div>

        <div className={`rounded-md border-2 p-gutter-md flex flex-col gap-gutter-sm ${estilo.cartao}`}>
          <div className="flex items-center justify-between gap-gutter-sm">
            <span className={`px-gutter-sm py-gutter-xs rounded-full font-headline text-label-sm inline-flex items-center gap-gutter-xs whitespace-nowrap ${estilo.selo}`}>
              <span className="material-symbols-outlined text-label-md" aria-hidden="true">warning</span>
              {rotulo}
            </span>
            {regua && <span className="font-mono text-label-sm text-light-on-surface tabular-nums">Canal: {fmtNivel(regua)} m</span>}
          </div>
          <h3 className={`font-headline text-title-lg ${estilo.texto}`}>{titulo || 'Título do aviso'}</h3>
          <p className={`font-body text-body-md whitespace-pre-line ${estilo.texto}`}>{mensagem || 'Orientação à população'}</p>
          {orientacoes.length > 0 && (
            <ul className={`list-disc pl-gutter-xl font-body text-body-md ${estilo.texto}`}>
              {orientacoes.map((o, i) => (
                <li key={i}>{o}</li>
              ))}
            </ul>
          )}
          <div className="pt-gutter-xs border-t border-light-outline-variant">
            <span className="font-headline text-label-sm text-light-on-surface">
              Áreas: {areas.length ? listaDeNomes(areas, 6) : 'nenhuma área selecionada'}
            </span>
          </div>
        </div>
      </div>
      <button type="button" className={`${BOTAO.secundario} self-start`} onClick={() => void tocarSomDeTeste()}>
        <span className="material-symbols-outlined text-title-lg" aria-hidden="true">volume_up</span>
        Ouvir o som neste computador
      </button>
    </article>
  );
}
