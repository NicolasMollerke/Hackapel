import { Tabs, TabList, TabTrigger, TabSlot, TabTriggerSlotProps, TabListProps } from 'expo-router/ui';
import { cssInterop } from 'nativewind';
import type { ComponentProps } from 'react';
import { Pressable, View } from 'react-native';

import { Icon, type IconName } from './icon';
import { ThemedText } from './themed-text';

// Tabs e TabSlot não são componentes do React Native: registra className -> style.
cssInterop(Tabs, { className: 'style' });
cssInterop(TabSlot, { className: 'style' });

// Na web, a barra de abas segue o protótipo: barra inferior com 4 abas em grade.
export default function AppTabs() {
  return (
    <Tabs className="flex-1 bg-light-surface">
      <TabSlot className="flex-1" />
      <TabList asChild>
        <CustomTabList>
          <TabTrigger name="index" href="/" asChild>
            <TabButton icon="map">Mapa</TabButton>
          </TabTrigger>
          <TabTrigger name="alertas" href="/alertas" asChild>
            <TabButton icon="notifications-active">Alertas</TabButton>
          </TabTrigger>
          <TabTrigger name="socorro" href="/socorro" asChild>
            <TabButton icon="emergency">Socorro</TabButton>
          </TabTrigger>
          <TabTrigger name="relatos" href="/relatos" asChild>
            <TabButton icon="campaign">Relatos</TabButton>
          </TabTrigger>
        </CustomTabList>
      </TabList>
    </Tabs>
  );
}

type TabButtonProps = { icon: IconName } & Omit<TabTriggerSlotProps, 'ref'> & Pick<ComponentProps<typeof Pressable>, 'ref'>;

export function TabButton({ icon, children, isFocused, ...props }: TabButtonProps) {
  return (
    <Pressable
      {...props}
      accessibilityRole="tab"
      accessibilityState={{ selected: isFocused }}
      className={`min-h-[60px] flex-1 items-center justify-center rounded-md px-gutter-xs py-gutter-xs ${
        isFocused ? 'bg-light-primary' : 'active:bg-light-surface-container-low'
      }`}>
      {/* A aba vem com flex em linha: a coluna fica aqui dentro. */}
      <View className="items-center gap-gutter-xs">
        <Icon name={icon} className={`text-headline-md ${isFocused ? 'text-light-on-primary' : 'text-light-on-surface-variant'}`} />
        <ThemedText variant="label" tone={isFocused ? 'onPrimary' : 'muted'}>
          {children}
        </ThemedText>
      </View>
    </Pressable>
  );
}

export function CustomTabList({ children, ...props }: TabListProps) {
  return (
    <View
      {...props}
      className="w-full items-center bg-light-surface-container-lowest px-gutter-md pb-gutter-md pt-gutter-sm">
      <View className="w-full max-w-3xl flex-row gap-gutter-xs rounded-lg border-2 border-light-outline bg-light-surface-container-lowest p-gutter-xs">
        {children}
      </View>
    </View>
  );
}
