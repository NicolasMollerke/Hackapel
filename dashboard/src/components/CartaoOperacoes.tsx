import { fmtInteiro } from '../lib/formato';
import type { ResumoOperacoes } from '../services/operacoes';
import { Cartao } from './Cartao';

const LINK = 'w-full min-h-11 px-gutter-md rounded border border-light-primary text-light-primary font-headline text-label-md inline-flex items-center justify-center hover:bg-light-surface-container focus-visible:outline-2 focus-visible:outline-light-primary';

/** SOS abertos e vagas nos abrigos. */
export function CartoesOperacoes({ r }: { r: ResumoOperacoes }) {
  return (
    <>
      <Cartao className="flex flex-col gap-gutter-sm">
        <span className="font-headline text-label-md text-light-on-surface-variant">SOS e ocorrências críticas abertas</span>
        <span className="font-headline text-display-lg-mobile tabular-nums">{r.sos_abertos}</span>
        <span className="font-body text-label-md">{r.sos_sem_responsavel} sem responsável · {r.ocorrencias_abertas} ocorrências abertas no total</span>
        <a href="#ocorrencias" className={LINK}>Ver ocorrências</a>
      </Cartao>
      <Cartao className="flex flex-col gap-gutter-sm">
        <span className="font-headline text-label-md text-light-on-surface-variant">Vagas em abrigos abertos</span>
        <span className="font-headline text-display-lg-mobile tabular-nums">{fmtInteiro(r.vagas)}</span>
        <span className="font-body text-label-md">{r.abrigos_abertos} abertos, {fmtInteiro(r.capacidade)} lugares · {r.itens_abaixo_do_minimo} itens abaixo do mínimo · {r.transportes_ativos} transportes ativos</span>
        <a href="#abrigos" className={LINK}>Ver abrigos</a>
      </Cartao>
    </>
  );
}
