import { useEffect, useRef } from 'react';

import logo from '../assets/logo.png';
import { fmtHora } from '../lib/formato';
import { GRUPOS, ITENS_MENU, type Tela } from '../lib/telas';

type Props = {
  atual: Tela;
  /** Número ao lado do item, quando maior que zero. */
  contagens: Partial<Record<Tela, number>>;
  ultimoAviso: string | null; // publicado_em do aviso mais recente
  /** Só em tela estreita: lá o menu é uma gaveta sobre o conteúdo. */
  aberto: boolean;
  onFechar: () => void;
};

/** Menu lateral: fixo a partir de 1024 px; abaixo disso, gaveta. A lista rola; o último aviso fica sempre visível. */
export function Sidebar({ atual, contagens, ultimoAviso, aberto, onFechar }: Props) {
  const fecharRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!aberto) return;
    const anterior = document.activeElement as HTMLElement | null;
    fecharRef.current?.focus();
    const tecla = (e: KeyboardEvent) => e.key === 'Escape' && onFechar();
    window.addEventListener('keydown', tecla);
    return () => {
      window.removeEventListener('keydown', tecla);
      anterior?.focus();
    };
  }, [aberto, onFechar]);

  return (
    <>
      {aberto && (
        <div aria-hidden="true" onClick={onFechar} className="lg:hidden fixed inset-0 z-40 bg-light-inverse-surface/40" />
      )}
      <aside
        id="menu-principal"
        aria-label="Menu principal"
        className={`${aberto ? 'flex' : 'hidden'} lg:flex fixed lg:sticky inset-y-0 left-0 lg:top-0 z-50 lg:z-auto h-dvh w-64 max-w-[85vw] shrink-0 bg-light-surface-container-lowest text-light-on-surface border-r border-light-outline-variant flex-col`}
      >
        <div className="shrink-0 flex flex-col gap-gutter-sm border-b border-light-outline-variant px-gutter-lg pt-gutter-lg pb-gutter-md">
          <button
            ref={fecharRef}
            type="button"
            onClick={onFechar}
            aria-label="Fechar menu"
            className="lg:hidden self-end min-h-11 min-w-11 rounded inline-flex items-center justify-center text-light-primary hover:bg-light-surface-container-low"
          >
            <span className="material-symbols-outlined text-headline-md" aria-hidden="true">close</span>
          </button>
          <img src={logo} alt="PluVigia Pelotas" className="block w-full h-auto px-gutter-sm" />
          <span className="px-gutter-sm font-headline text-label-sm text-light-on-surface-variant">
            Defesa Civil · motor MARÉ v2
          </span>
        </div>

        <nav aria-label="Seções do painel" className="flex-1 min-h-0 overflow-y-auto p-gutter-lg flex flex-col gap-gutter-lg">
          {GRUPOS.map((grupo) => {
            const itens = ITENS_MENU.filter((i) => i.grupo === grupo);
            if (itens.length === 0) return null;
            return (
              <div key={grupo} role="group" aria-label={grupo} className="flex flex-col gap-gutter-xs">
                <span className="px-gutter-md font-headline text-label-sm text-light-on-surface-variant">{grupo}</span>
                {itens.map((item) => {
                  const ativo = item.tela === atual;
                  const n = contagens[item.tela] ?? 0;
                  return (
                    <a
                      key={item.tela}
                      href={`#${item.tela}`}
                      onClick={onFechar}
                      aria-current={ativo ? 'page' : undefined}
                      className={`min-h-[44px] px-gutter-md py-gutter-sm rounded flex items-center justify-between gap-gutter-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-light-primary ${
                        ativo ? 'bg-light-primary text-light-on-primary' : 'text-light-on-surface hover:bg-light-surface-container-low'
                      }`}
                    >
                      <span className="flex items-center gap-gutter-sm">
                        <span className={`material-symbols-outlined text-headline-md ${ativo ? 'icone-preenchido' : ''}`} aria-hidden="true">
                          {item.icone}
                        </span>
                        <span className="font-headline text-label-md">{item.rotulo}</span>
                      </span>
                      {n > 0 && (
                        <span
                          aria-label={`${n} ${item.tela === 'ocorrencias' ? 'SOS ou críticas abertas' : 'pendentes'}`}
                          className="px-gutter-sm py-gutter-xs rounded-full bg-risk-prepare text-on-risk-prepare font-headline text-label-sm tabular-nums"
                        >
                          {n}
                        </span>
                      )}
                    </a>
                  );
                })}
              </div>
            );
          })}
        </nav>

        {ultimoAviso && (
          <div className="shrink-0 border-t border-light-outline-variant px-gutter-lg py-gutter-md flex flex-col gap-gutter-xs">
            <span className="font-headline text-label-sm text-light-on-surface-variant">Último aviso publicado às</span>
            <span className="font-body text-body-md text-light-on-surface tabular-nums">{fmtHora(ultimoAviso)}</span>
          </div>
        )}
      </aside>
    </>
  );
}
