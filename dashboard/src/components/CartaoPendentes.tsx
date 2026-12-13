import { Cartao } from './Cartao';

export function CartaoPendentes({ pendentes }: { pendentes: number }) {
  return (
    <Cartao className="flex flex-col justify-between gap-gutter-sm">
      <div className="flex items-center justify-between gap-gutter-sm">
        <span className="font-headline text-label-md text-light-on-surface-variant">Previsões aguardando decisão</span>
        <span className="material-symbols-outlined text-title-lg text-light-primary" aria-hidden="true">
          pending_actions
        </span>
      </div>
      <span className="font-headline text-display-lg-mobile text-light-primary tabular-nums">{pendentes}</span>
      <a
        href="#validar-previsoes"
        className="w-full min-h-10 px-gutter-md py-gutter-xs bg-light-primary text-light-on-primary rounded font-headline font-bold inline-flex items-center justify-center gap-gutter-xs hover:bg-light-primary-container"
      >
        <span className="font-headline text-label-md">Decidir</span>
      </a>
    </Cartao>
  );
}
