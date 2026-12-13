const BASE =
  'min-h-11 px-gutter-md py-gutter-xs rounded font-headline text-label-md inline-flex items-center justify-center gap-gutter-xs disabled:opacity-60 disabled:cursor-not-allowed focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-light-primary';

export const BOTAO = {
  primario: `${BASE} bg-light-primary text-light-on-primary hover:bg-light-primary-container`,
  secundario: `${BASE} border border-light-primary bg-light-surface-container-lowest text-light-primary hover:bg-light-surface-container`,
  perigo: `${BASE} bg-risk-evacuate text-on-risk-evacuate hover:opacity-90`,
};

export const CAMPO =
  'min-h-11 w-full rounded border border-light-outline bg-light-surface-container-lowest px-gutter-md py-gutter-xs font-body text-body-md text-light-on-surface';

export const TH = 'py-gutter-sm px-gutter-sm text-left font-headline text-label-md text-light-on-surface-variant';
export const TD = 'py-gutter-sm px-gutter-sm font-body text-body-md text-light-on-surface align-top';
export const NUM = 'font-body text-body-md tabular-nums';
