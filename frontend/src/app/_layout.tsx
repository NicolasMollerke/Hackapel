import '@/global.css';

import { Lato_400Regular } from '@expo-google-fonts/lato/400Regular';
import { RedHatMono_600SemiBold } from '@expo-google-fonts/red-hat-mono/600SemiBold';
import { RedHatText_600SemiBold } from '@expo-google-fonts/red-hat-text/600SemiBold';
import { RedHatText_700Bold } from '@expo-google-fonts/red-hat-text/700Bold';
import { useFonts } from 'expo-font';
import * as SplashScreen from 'expo-splash-screen';
import { useEffect } from 'react';

import AppTabs from '@/components/app-tabs';

SplashScreen.preventAutoHideAsync();

export default function RootLayout() {
  // Os nomes das chaves são os usados em fontFamily no design-tokens.js.
  const [fontsLoaded, fontError] = useFonts({
    RedHatText_600SemiBold,
    RedHatText_700Bold,
    Lato_400Regular,
    RedHatMono_600SemiBold,
  });
  const ready = fontsLoaded || fontError !== null;

  useEffect(() => {
    if (ready) {
      SplashScreen.hideAsync();
    }
  }, [ready]);

  // A splash continua na tela até as fontes carregarem (ou falharem: aí seguimos com as do sistema).
  if (!ready) {
    return null;
  }

  return <AppTabs />;
}
