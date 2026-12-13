import { Pressable } from 'react-native';

import { Icon } from '@/components/icon';

type LocateButtonProps = {
  onPress: () => void;
  disabled: boolean;
};

/** Centraliza o mapa na posição do usuário. */
export function LocateButton({ onPress, disabled }: LocateButtonProps) {
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled}
      accessibilityRole="button"
      accessibilityLabel="Centralizar minha localização"
      accessibilityHint={disabled ? 'Permita o acesso à localização para usar' : undefined}
      accessibilityState={{ disabled }}
      className={`h-[56px] w-[56px] items-center justify-center rounded border-2 border-light-outline bg-light-surface-container-lowest active:bg-light-surface-container-low ${
        disabled ? 'opacity-50' : ''
      }`}>
      <Icon name="my-location" className="text-headline-md text-light-primary" />
    </Pressable>
  );
}
