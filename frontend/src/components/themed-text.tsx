import { Text, type TextProps } from 'react-native';

import { useModoAcessivel } from '@/hooks/use-modo-acessivel';

// Variantes de texto do design system (classes geradas a partir de design-tokens.js).
const VARIANTS = {
  headline: 'font-headline text-headline-lg',
  title: 'font-title text-title-lg',
  titleSmall: 'font-title text-title-md',
  body: 'font-body text-body-md',
  bodyLarge: 'font-body text-body-lg',
  label: 'font-label text-label-md',
  labelSmall: 'font-label text-label-sm',
  mono: 'font-mono text-mono-md',
} as const;

// Modo acessível: letras bem maiores, sem fonte monoespaçada. O limite de ampliação evita que a soma com a
// fonte máxima do sistema deixe uma palavra maior que a tela.
const ACESSIVEIS: Record<keyof typeof VARIANTS, string> = {
  headline: 'font-headline text-acessivel-xl',
  title: 'font-title text-acessivel-lg',
  titleSmall: 'font-title text-acessivel-md',
  body: 'font-body text-acessivel-md',
  bodyLarge: 'font-body text-acessivel-md',
  label: 'font-label text-acessivel-md',
  labelSmall: 'font-label text-acessivel-md',
  mono: 'font-label text-acessivel-md',
};
const AMPLIACAO = { headline: 1.35, title: 1.45 } as Partial<Record<keyof typeof VARIANTS, number>>;

const TONES = {
  default: 'text-light-on-surface',
  muted: 'text-light-on-surface-variant',
  primary: 'text-light-primary',
  onPrimary: 'text-light-on-primary',
} as const;

export type ThemedTextProps = TextProps & {
  variant?: keyof typeof VARIANTS;
  /** Cor do texto. Use 'none' quando a cor vier do className (ex.: text-on-risk-evacuate). */
  tone?: keyof typeof TONES | 'none';
};

export function ThemedText({
  variant = 'body',
  tone = 'default',
  className = '',
  ...rest
}: ThemedTextProps) {
  const { ativo } = useModoAcessivel();
  // No modo acessível não há texto apagado: contraste máximo.
  const toneClass = tone === 'none' ? '' : TONES[ativo && tone === 'muted' ? 'default' : tone];
  return (
    <Text
      className={`${ativo ? ACESSIVEIS[variant] : VARIANTS[variant]} ${toneClass} ${className}`}
      maxFontSizeMultiplier={ativo ? AMPLIACAO[variant] ?? 1.65 : undefined}
      {...rest}
    />
  );
}
