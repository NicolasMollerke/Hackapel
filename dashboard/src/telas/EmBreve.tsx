import { CLASSE_CARTAO } from '../components/Cartao';

export function EmBreve({ titulo }: { titulo: string }) {
  return (
    <>
      <h1 className="font-headline text-headline-lg text-light-on-surface">{titulo}</h1>
      <div className={`${CLASSE_CARTAO} flex items-center gap-gutter-md max-w-2xl`}>
        <span className="material-symbols-outlined text-headline-lg text-light-primary" aria-hidden="true">
          construction
        </span>
        <div className="flex flex-col gap-gutter-xs">
          <span className="font-headline text-title-md text-light-on-surface">Em breve</span>
          <span className="font-body text-body-md text-light-on-surface-variant">
            Esta seção do painel ainda está sendo construída.
          </span>
        </div>
      </div>
    </>
  );
}
