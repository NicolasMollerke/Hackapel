import { numeroVersao } from '../lib/formato';

export function Rodape({ versaoModelo }: { versaoModelo: string | null }) {
  const versao = numeroVersao(versaoModelo);
  return (
    <footer className="px-gutter-xl py-gutter-md border-t border-light-outline-variant bg-light-surface-container-lowest flex items-center justify-between gap-gutter-md">
      <span className="font-body text-label-sm text-light-on-surface-variant">
        Dados meteorológicos: Open-Meteo.com (CC BY 4.0)
      </span>
      <span className="font-mono text-label-sm text-light-on-surface-variant tabular-nums">
        {versao ? `MARÉ v${versao} • ` : ''}Pelotas/RS
      </span>
    </footer>
  );
}
