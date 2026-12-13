import type { IconName } from '@/components/icon';
import type { TipoAlerta } from '@/services/api';

/** Rótulo e ícone de cada tipo de alerta (usado quando o alerta não tem ação por região). */
export const TIPOS_ALERTA: Record<TipoAlerta, { label: string; icon: IconName }> = {
  evacuacao: { label: 'Evacuação', icon: 'directions-run' },
  alerta_cheia: { label: 'Alerta de cheia', icon: 'water' },
  interdicao_via: { label: 'Via interditada', icon: 'block' },
  abrigo_aberto: { label: 'Abrigo aberto', icon: 'home-work' },
  informativo: { label: 'Informativo', icon: 'info' },
};
