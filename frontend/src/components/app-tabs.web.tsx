import { Tabs, TabList, TabTrigger, TabSlot, TabTriggerSlotProps, TabListProps } from 'expo-router/ui';
import { cssInterop } from 'nativewind';
import type { ComponentProps } from 'react';
import { Pressable, View } from 'react-native';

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
            <TabButton>Alertas</TabButton>
          </TabTrigger>
          <TabTrigger name="abrigos" href="/abrigos" asChild>
            <TabButton>Abrigos</TabButton>
          </TabTrigger>
          <TabTrigger name="socorro" href="/socorro" asChild>
            <TabButton>Socorro</TabButton>
          </TabTrigger>
          <TabTrigger name="cadastros" href="/cadastros" asChild>
            <TabButton>Cadastros</TabButton>
          </TabTrigger>
        </CustomTabList>
      </TabList>
    </Tabs>
  );
}

type TabButtonProps = Omit<TabTriggerSlotProps, 'ref'> & Pick<ComponentProps<typeof Pressable>, 'ref'>;

export function TabButton({ children, isFocused, ...props }: TabButtonProps) {
  return (
    <Pressable
      {...props}
      accessibilityRole="tab"
      accessibilityState={{ selected: isFocused }}
      className={`min-h-[60px] flex-1 items-center justify-center rounded-md px-gutter-xs py-gutter-xs ${
        isFocused ? 'bg-light-primary' : 'active:bg-light-surface-container-low'
      }`}>
      <ThemedText variant="label" tone={isFocused ? 'onPrimary' : 'muted'}>
        {children}
      </ThemedText>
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
