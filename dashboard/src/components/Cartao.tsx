import type { ReactNode } from 'react';

/** Moldura comum dos cartões do protótipo. */
export const CLASSE_CARTAO = 'bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-gutter-lg min-w-0';

export function Cartao({ className = '', children, rotulo }: { className?: string; children: ReactNode; rotulo?: string }) {
  return (
    <article aria-label={rotulo} className={`${CLASSE_CARTAO} ${className}`}>
      {children}
    </article>
  );
}
