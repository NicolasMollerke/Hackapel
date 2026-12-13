import logo from '../assets/logo.png';
import { fmtHora } from '../lib/formato';
import { ITENS_MENU, type Tela } from '../lib/telas';

type Props = {
  atual: Tela;
  pendentes: number | null;
  ultimoAviso: string | null; // publicado_em do aviso mais recente
};

export function Sidebar({ atual, pendentes, ultimoAviso }: Props) {
  return (
    <aside
      aria-label="Menu principal do Painel MARÉ"
      className="min-h-screen w-64 shrink-0 bg-light-primary text-light-on-primary border-r border-light-outline flex flex-col justify-between p-gutter-lg"
    >
      <div className="flex flex-col gap-gutter-xl">
        <div className="flex flex-col gap-gutter-sm border-b border-light-primary-container pb-gutter-md">
          {/* Fundo claro: o "Vigia" da logo é cinza-escuro e sumiria no azul do menu. */}
          <div className="rounded-md bg-light-surface-container-lowest px-gutter-md py-gutter-sm">
            <img src={logo} alt="PluVigia Pelotas" className="block w-full h-auto" />
          </div>
          <div className="flex flex-col px-gutter-sm">
            <span className="font-headline text-title-md text-light-on-primary">Painel MARÉ</span>
            <span className="font-headline text-label-sm text-light-on-primary-container">Defesa Civil · Pelotas</span>
          </div>
        </div>

        <nav aria-label="Seções do painel" className="flex flex-col gap-gutter-xs">
          {ITENS_MENU.map((item) => {
            const ativo = item.tela === atual;
            return (
              <a
                key={item.tela}
                href={`#${item.tela}`}
                aria-current={ativo ? 'page' : 'false'}
                className={
                  ativo
                    ? 'min-h-[44px] px-gutter-md py-gutter-sm rounded bg-light-surface-container-lowest text-light-primary flex items-center justify-between gap-gutter-sm'
                    : 'min-h-[44px] px-gutter-md py-gutter-sm rounded text-light-on-primary hover:bg-light-primary-container flex items-center justify-between gap-gutter-sm'
                }
              >
                <span className="flex items-center gap-gutter-sm">
                  <span
                    className={`material-symbols-outlined text-title-lg ${ativo ? 'icone-preenchido' : ''}`}
                    aria-hidden="true"
                  >
                    {item.icone}
                  </span>
                  <span className="font-headline text-label-md">{item.rotulo}</span>
                </span>
                {item.tela === 'validar-previsoes' && pendentes !== null && pendentes > 0 && (
                  <span className="px-gutter-sm py-gutter-xs rounded-full bg-risk-prepare text-on-risk-prepare font-headline text-label-sm tabular-nums">
                    {pendentes}
                  </span>
                )}
              </a>
            );
          })}
        </nav>
      </div>

      {ultimoAviso && (
        <div className="border-t border-light-primary-container pt-gutter-md flex flex-col gap-gutter-xs">
          <span className="font-headline text-label-sm text-light-on-primary-container">Último aviso publicado às</span>
          <span className="font-mono text-mono-md text-light-on-primary tabular-nums">{fmtHora(ultimoAviso)}</span>
        </div>
      )}
    </aside>
  );
}
