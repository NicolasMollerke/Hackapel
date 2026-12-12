import { fmtDiaSemana, fmtInteiro } from '../lib/formato';
import { CLASSE_NIVEL_TEMPO } from '../lib/risco';
import type { AlertaTempo, DiaTempo, NivelTempo } from '../services/api';
import { Cartao } from './Cartao';

type Props = { dias: DiaTempo[]; alertas: AlertaTempo[] };

const CLASSE_PILULA = 'px-gutter-sm py-gutter-xs rounded-full font-mono text-label-sm tabular-nums';

/** Cada coluna usa o nível da ameaça correspondente em /tempo/alertas. */
function Celula({ texto, nivel, ultima = false }: { texto: string; nivel: NivelTempo | undefined; ultima?: boolean }) {
  return (
    <td className={ultima ? 'py-gutter-sm pl-gutter-sm' : 'py-gutter-sm px-gutter-sm'}>
      {nivel && texto !== '—' ? (
        <span className={`${CLASSE_PILULA} ${CLASSE_NIVEL_TEMPO[nivel]}`}>{texto}</span>
      ) : (
        <span className="font-mono text-label-sm text-light-on-surface-variant tabular-nums">{texto}</span>
      )}
    </td>
  );
}

const com = (valor: number | null, unidade: string) => (valor === null ? '—' : `${fmtInteiro(valor)}${unidade}`);

export function TabelaTempo({ dias, alertas }: Props) {
  const nivel = (dia: string, ameaca: string) => alertas.find((a) => a.dia === dia && a.ameaca === ameaca)?.nivel;
  return (
    <Cartao className="flex flex-col gap-gutter-md">
      <header className="flex items-center justify-between gap-gutter-sm">
        <h2 className="font-headline text-title-lg text-light-on-surface">
          Tempo severo – próximos {dias.length} {dias.length === 1 ? 'dia' : 'dias'}
        </h2>
        <span className="material-symbols-outlined text-title-lg text-light-primary" aria-hidden="true">
          thunderstorm
        </span>
      </header>

      {dias.length === 0 ? (
        <span className="font-body text-body-md text-light-on-surface-variant">Sem previsão do tempo na última rodada.</span>
      ) : (
        <div className="w-full overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-light-outline-variant text-light-on-surface-variant">
                <th className="py-gutter-xs pr-gutter-sm font-headline text-label-sm">Dia</th>
                <th className="py-gutter-xs px-gutter-sm font-headline text-label-sm">Chuva</th>
                <th className="py-gutter-xs px-gutter-sm font-headline text-label-sm">Máx 1h</th>
                <th className="py-gutter-xs px-gutter-sm font-headline text-label-sm">Rajada</th>
                <th className="py-gutter-xs px-gutter-sm font-headline text-label-sm">Temp.</th>
                <th className="py-gutter-xs pl-gutter-sm font-headline text-label-sm">Trovoada</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-light-surface-variant">
              {dias.map((d) => (
                <tr key={d.dia}>
                  <td className="py-gutter-sm pr-gutter-sm font-headline text-label-md text-light-on-surface">
                    <span className="inline-flex items-center gap-gutter-xs" title={d.pior_nivel ? `Pior nível do dia: ${d.pior_nivel}` : undefined}>
                      {d.pior_nivel && (
                        <span className={`w-2 h-2 rounded-full shrink-0 ${CLASSE_NIVEL_TEMPO[d.pior_nivel].split(' ')[0]}`} aria-hidden="true" />
                      )}
                      {fmtDiaSemana(d.dia)}
                    </span>
                  </td>
                  <Celula texto={com(d.chuva_mm, ' mm')} nivel={nivel(d.dia, 'Chuva forte')} />
                  <Celula texto={com(d.chuva_max_1h_mm, ' mm')} nivel={nivel(d.dia, 'Chuva forte')} />
                  <Celula texto={com(d.rajada_kmh, ' km/h')} nivel={nivel(d.dia, 'Ventania')} />
                  <td className="py-gutter-sm px-gutter-sm font-mono text-label-sm text-light-on-surface tabular-nums">
                    {com(d.temp_max_c, '°')} / {com(d.temp_min_c, '°')}
                  </td>
                  <Celula
                    texto={d.prob_trovoada === null ? '—' : `${fmtInteiro(d.prob_trovoada * 100)}%`}
                    nivel={nivel(d.dia, 'Tempestade / raios')}
                    ultima
                  />
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Cartao>
  );
}
