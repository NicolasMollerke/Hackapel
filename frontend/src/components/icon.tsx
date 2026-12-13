import MaterialIcons from '@expo/vector-icons/MaterialIcons';
import { cssInterop } from 'nativewind';
import type { ComponentProps } from 'react';
import { Platform } from 'react-native';

import { fontSize } from '@/constants/design-tokens';

// Ícones do Material (equivalentes aos Material Symbols do protótipo).
// Cor e tamanho vêm do className: text-light-primary text-headline-md.
cssInterop(MaterialIcons, {
  className: { target: 'style', nativeStyleToProp: { color: true, fontSize: 'size' } },
});

export type IconName = ComponentProps<typeof MaterialIcons>['name'];

type IconProps = { name: IconName; className?: string };

// Na web, o tamanho padrão da biblioteca (12) vence o className: o tamanho vai também como prop.
function tamanhoNaWeb(className: string): { size?: number } {
  if (Platform.OS !== 'web') return {};
  const nome = /text-((?:display|headline|title|body|label|mono|acessivel)-[\w-]+)/.exec(className)?.[1] as keyof typeof fontSize | undefined;
  const valor = nome && fontSize[nome];
  return valor ? { size: parseFloat(valor[0] as string) } : {};
}

export function Icon({ name, className = '' }: IconProps) {
  return (
    <MaterialIcons
      name={name}
      {...tamanhoNaWeb(className)}
      className={className}
      accessibilityElementsHidden
      importantForAccessibility="no"
    />
  );
}
