import MaterialIcons from '@expo/vector-icons/MaterialIcons';
import { cssInterop } from 'nativewind';
import type { ComponentProps } from 'react';

// Ícones do Material (equivalentes aos Material Symbols do protótipo).
// Cor e tamanho vêm do className: text-light-primary text-headline-md.
cssInterop(MaterialIcons, {
  className: { target: 'style', nativeStyleToProp: { color: true, fontSize: 'size' } },
});

export type IconName = ComponentProps<typeof MaterialIcons>['name'];

type IconProps = { name: IconName; className?: string };

export function Icon({ name, className = '' }: IconProps) {
  return (
    <MaterialIcons
      name={name}
      className={className}
      accessibilityElementsHidden
      importantForAccessibility="no"
    />
  );
}
