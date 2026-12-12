// Tema do app: todos os valores vêm de src/constants/design-tokens.js (fonte única).
// Não adicione cores, tamanhos ou espaçamentos aqui; edite o arquivo de tokens.
const tokens = require('./src/constants/design-tokens');

// No React Native o peso já está na família da fonte (RedHatText_700Bold...).
// Repetir fontWeight faria o Android aplicar negrito sintético por cima.
const fontSize = Object.fromEntries(
  Object.entries(tokens.fontSize).map(([name, [size, { lineHeight, letterSpacing }]]) => [
    name,
    [size, { lineHeight, letterSpacing }],
  ]),
);

/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./src/**/*.{js,jsx,ts,tsx}'],
  presets: [require('nativewind/preset')],
  // O app só tem tema claro. 'class' (e não o padrão 'media') evita o erro do NativeWind
  // na web: "Cannot manually set color scheme, as dark mode is type 'media'".
  darkMode: 'class',
  theme: {
    extend: {
      colors: tokens.colors,
      borderRadius: tokens.borderRadius,
      spacing: tokens.spacing,
      fontFamily: tokens.fontFamily,
      fontSize,
    },
  },
  plugins: [],
};
