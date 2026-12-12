import { NativeTabs } from 'expo-router/native-tabs';
import { useColorScheme } from 'react-native';

import { Colors } from '@/constants/theme';

export default function AppTabs() {
  const scheme = useColorScheme();
  const colors = Colors[scheme === 'dark' ? 'dark' : 'light'];

  return (
    <NativeTabs
      backgroundColor={colors.background}
      indicatorColor={colors.backgroundElement}
      labelStyle={{ selected: { color: colors.text } }}>
      <NativeTabs.Trigger name="index">
        <NativeTabs.Trigger.Label>Alertas</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="exclamationmark.triangle.fill" md="warning" />
      </NativeTabs.Trigger>

      <NativeTabs.Trigger name="abrigos">
        <NativeTabs.Trigger.Label>Abrigos</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="house.fill" md="home" />
      </NativeTabs.Trigger>

      <NativeTabs.Trigger name="socorro">
        <NativeTabs.Trigger.Label>Socorro</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="sos" md="emergency" />
      </NativeTabs.Trigger>

      <NativeTabs.Trigger name="cadastros">
        <NativeTabs.Trigger.Label>Cadastros</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="person.3.fill" md="group" />
      </NativeTabs.Trigger>
    </NativeTabs>
  );
}
