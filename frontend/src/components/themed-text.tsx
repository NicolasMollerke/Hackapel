import { Text, type TextProps } from 'react-native';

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
  const toneClass = tone === 'none' ? '' : TONES[tone];
  return <Text className={`${VARIANTS[variant]} ${toneClass} ${className}`} {...rest} />;
}
