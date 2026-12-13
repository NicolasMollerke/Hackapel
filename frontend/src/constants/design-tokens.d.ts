// Tipos de design-tokens.js (o arquivo é CommonJS para o tailwind.config.js poder carregá-lo).

type FontSizeToken = [
  size: string,
  options: { lineHeight: string; letterSpacing: string; fontWeight: string },
];

export declare const colors: {
  readonly 'risk-normal': string;
  readonly 'on-risk-normal': string;
  readonly 'risk-normal-container': string;
  readonly 'on-risk-normal-container': string;
  readonly 'risk-attention': string;
  readonly 'on-risk-attention': string;
  readonly 'risk-attention-container': string;
  readonly 'on-risk-attention-container': string;
  readonly 'risk-prepare': string;
  readonly 'on-risk-prepare': string;
  readonly 'risk-prepare-container': string;
  readonly 'on-risk-prepare-container': string;
  readonly 'risk-evacuate': string;
  readonly 'on-risk-evacuate': string;
  readonly 'risk-evacuate-container': string;
  readonly 'on-risk-evacuate-container': string;
  readonly [name: `light-${string}`]: string;
};

export declare const borderRadius: Record<'sm' | 'DEFAULT' | 'md' | 'lg' | 'full', string>;

export declare const spacing: Record<
  'gutter-xs' | 'gutter-sm' | 'gutter-md' | 'gutter-lg' | 'gutter-xl' | 'section' | 'page-margin',
  string
>;

export declare const fontFamily: Record<
  'display' | 'headline' | 'title' | 'label' | 'body' | 'mono',
  string[]
>;

export declare const fontSize: Record<
  | 'display-lg'
  | 'display-lg-mobile'
  | 'headline-lg'
  | 'headline-md'
  | 'title-lg'
  | 'title-md'
  | 'body-lg'
  | 'body-md'
  | 'label-lg'
  | 'label-md'
  | 'label-sm'
  | 'mono-md'
  | 'acessivel-xl'
  | 'acessivel-lg'
  | 'acessivel-md',
  FontSizeToken
>;

export declare const mapFillOpacity: number;
