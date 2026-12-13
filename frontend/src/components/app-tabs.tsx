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
        <NativeTabs.Trigger.Label>Mapa</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="map.fill" md="map" />
      </NativeTabs.Trigger>

      <NativeTabs.Trigger name="alertas">
        <NativeTabs.Trigger.Label>Alertas</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="bell.badge.fill" md="notifications_active" />
      </NativeTabs.Trigger>

      <NativeTabs.Trigger name="socorro">
        <NativeTabs.Trigger.Label>Socorro</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="sos" md="emergency" />
      </NativeTabs.Trigger>

      <NativeTabs.Trigger name="relatos">
        <NativeTabs.Trigger.Label>Relatos</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="megaphone.fill" md="campaign" />
      </NativeTabs.Trigger>
    </NativeTabs>
  );
}
