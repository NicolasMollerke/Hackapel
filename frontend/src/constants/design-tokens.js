/**
 * Design system do app (fonte única) — extraído de docs/design/mapa-stitch.html.
 *
 * TODAS as telas devem usar as classes Tailwind geradas a partir destes tokens
 * (bg-risk-evacuate, text-light-on-surface, p-gutter-md, font-headline, text-title-md...)
 * e, onde className não funciona (ex.: polígonos e marcadores do react-native-maps),
 * importar os valores daqui. Nunca use cores, tamanhos ou espaçamentos soltos no código.
 *
 * O tailwind.config.js importa este arquivo; não repita estes valores em outro lugar.
 * Arquivo em CommonJS porque o tailwind.config.js é carregado pelo Node.
 */

const colors = {
  'risk-normal': '#006D30',
  'on-risk-normal': '#FFFFFF',
  'risk-normal-container': '#95F8A7',
  'on-risk-normal-container': '#00210A',
  'risk-attention': '#805600',
  'on-risk-attention': '#FFFFFF',
  'risk-attention-container': '#FFDDB0',
  'on-risk-attention-container': '#281800',
  'risk-prepare': '#AC3400',
  'on-risk-prepare': '#FFFFFF',
  'risk-prepare-container': '#FFDBD0',
  'on-risk-prepare-container': '#390C00',
  'risk-evacuate': '#B91C1C',
  'on-risk-evacuate': '#FFFFFF',
  'risk-evacuate-container': '#FFDAD6',
  'on-risk-evacuate-container': '#410002',
  'light-primary': '#001835',
  'light-on-primary': '#FFFFFF',
  'light-primary-container': '#0F2D52',
  'light-on-primary-container': '#A1BBE8',
  'light-secondary': '#2D3746',
  'light-on-secondary': '#FFFFFF',
  'light-secondary-container': '#646D7F',
  'light-on-secondary-container': '#FFFFFF',
  'light-error': '#740006',
  'light-on-error': '#FFFFFF',
  'light-error-container': '#CF2D29',
  'light-on-error-container': '#FFFFFF',
  'light-background': '#F8F9FF',
  'light-on-background': '#0D1C2E',
  'light-surface': '#F8F9FF',
  'light-surface-dim': '#B9C7DF',
  'light-surface-bright': '#F8F9FF',
  'light-surface-container-lowest': '#FFFFFF',
  'light-surface-container-low': '#EFF4FF',
  'light-surface-container': '#DCE9FF',
  'light-surface-container-high': '#CFDEF6',
  'light-surface-container-highest': '#C4D3EB',
  'light-on-surface': '#031223',
  'light-surface-variant': '#E0E2EB',
  'light-on-surface-variant': '#33363D',
  'light-outline': '#4F525A',
  'light-outline-variant': '#6A6D75',
  'light-inverse-surface': '#233144',
  'light-inverse-on-surface': '#EAF1FF',
  'light-inverse-primary': '#ADC8F5',
};

const borderRadius = {
  sm: '4px',
  DEFAULT: '8px',
  md: '12px',
  lg: '16px',
  full: '9999px',
};

const spacing = {
  'gutter-xs': '4px',
  'gutter-sm': '8px',
  'gutter-md': '12px',
  'gutter-lg': '16px',
  'gutter-xl': '24px',
  section: '32px',
  'page-margin': '16px',
};

/**
 * Nomes das fontes carregadas com @expo-google-fonts (ver src/app/_layout.tsx).
 * No React Native cada peso é uma família separada, por isso o peso do protótipo
 * (600/700 no Red Hat Text, 400 no Lato, 600 no Red Hat Mono) já vem na família.
 */
const fontFamily = {
  display: ['RedHatText_700Bold'],
  headline: ['RedHatText_700Bold'],
  title: ['RedHatText_700Bold'],
  label: ['RedHatText_600SemiBold'],
  body: ['Lato_400Regular'],
  mono: ['RedHatMono_600SemiBold'],
};

/** [tamanho, { lineHeight, letterSpacing, fontWeight }] — valores do protótipo. */
const fontSize = {
  'display-lg': ['36px', { lineHeight: '42px', letterSpacing: '-0.25px', fontWeight: '700' }],
  'display-lg-mobile': ['28px', { lineHeight: '34px', letterSpacing: '-0.25px', fontWeight: '700' }],
  'headline-lg': ['24px', { lineHeight: '30px', letterSpacing: '0px', fontWeight: '700' }],
  'headline-md': ['20px', { lineHeight: '26px', letterSpacing: '0px', fontWeight: '700' }],
  'title-lg': ['18px', { lineHeight: '24px', letterSpacing: '0px', fontWeight: '700' }],
  'title-md': ['16px', { lineHeight: '22px', letterSpacing: '0px', fontWeight: '700' }],
  'body-lg': ['18px', { lineHeight: '26px', letterSpacing: '0px', fontWeight: '400' }],
  'body-md': ['16px', { lineHeight: '24px', letterSpacing: '0px', fontWeight: '400' }],
  'label-lg': ['16px', { lineHeight: '20px', letterSpacing: '0px', fontWeight: '700' }],
  'label-md': ['14px', { lineHeight: '18px', letterSpacing: '0px', fontWeight: '600' }],
  'label-sm': ['12px', { lineHeight: '16px', letterSpacing: '0.25px', fontWeight: '600' }],
  // Modo acessível: cada variante do ThemedText usa um destes no lugar do seu.
  'acessivel-xl': ['34px', { lineHeight: '42px', letterSpacing: '0px', fontWeight: '700' }],
  'acessivel-lg': ['26px', { lineHeight: '34px', letterSpacing: '0px', fontWeight: '700' }],
  'acessivel-md': ['22px', { lineHeight: '31px', letterSpacing: '0px', fontWeight: '400' }],
  'mono-md': ['14px', { lineHeight: '18px', letterSpacing: '0px', fontWeight: '600' }],
};

/** Opacidade do preenchimento dos polígonos de risco no mapa (a borda é sólida). */
const mapFillOpacity = 0.35;

module.exports = { colors, borderRadius, spacing, fontFamily, fontSize, mapFillOpacity };
