import { NativeTabs } from 'expo-router/native-tabs';

import { colors, fontFamily, fontSize } from '@/constants/design-tokens';

// As abas nativas não aceitam className: as cores e a fonte vêm direto dos tokens.
const labelBase = {
  fontFamily: fontFamily.label[0],
  fontSize: parseFloat(fontSize['label-md'][0]),
};

export default function AppTabs() {
  return (
    <NativeTabs
      backgroundColor={colors['light-surface-container-lowest']}
      indicatorColor={colors['light-surface-container']}
      tintColor={colors['light-primary']}
      iconColor={{
        default: colors['light-on-surface-variant'],
        selected: colors['light-primary'],
      }}
      labelStyle={{
        default: { ...labelBase, color: colors['light-on-surface-variant'] },
        selected: { ...labelBase, color: colors['light-primary'] },
      }}>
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
