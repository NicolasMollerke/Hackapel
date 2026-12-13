import { rotuloCenario } from '../lib/cenarios';
import { BOTAO } from '../lib/estilos';
import { fmtDataHora, fmtMetros, fmtNivel } from '../lib/formato';
import { CLASSE_STATUS, NOME_STATUS } from '../lib/risco';
import { casas, domicilios, emBairros, nomePrazo, piorQueD } from '../lib/situacao';
import type { CodigoCenario } from '../services/api';
import type { HorizonteRodada } from '../services/central';
import { Cartao } from './Cartao';
import { Recado, Selo } from './ui';

/** Bairros atingidos, do mais para o menos; null quando a rodada não detalha este prazo. */
export type Bairros = Record<number, string[] | null | undefined>;

const PERGUNTA: Partial<Record<CodigoCenario, string>> = { A: 'Se a proteção funcionar', D: 'Se um dique falhar' };
const MOSTRAR = 3;

type Props = {
  horizonte: HorizonteRodada;
  /** Cenários do cartão; o primeiro com `destaque` fica em evidência. */
  cenarios: CodigoCenario[];
  destaque: CodigoCenario | null;
  bairros: Bairros;
  publicada: number | null;
  onAbrir: (id: number, cenario: CodigoCenario) => void;
};

/** Um prazo: nível com a faixa e, lado a lado, o que acontece com e sem a proteção. */
export function CartaoPrazo({ horizonte: h, cenarios, destaque, bairros, publicada, onAbrir }: Props) {
  const prazo = nomePrazo(h.horizonte_horas);
  const { p05, p50, p95 } = h.nivel;
  const comBombasParadas = piorQueD(h);
  return (
    <Cartao rotulo={prazo} className="flex flex-col gap-gutter-md">
      <header className="flex flex-col gap-gutter-xs">
        <h2 className="font-headline text-title-lg text-light-on-surface">
          {prazo}
          {h.alvo_em && <span className="font-body text-body-md text-light-on-surface-variant"> · {fmtDataHora(h.alvo_em)}</span>}
        </h2>
        <p className="font-body text-body-lg text-light-on-surface">
          <strong>{fmtMetros(p50)}</strong>
          {p05 !== null && p95 !== null && p05 !== p95 && ` (entre ${fmtNivel(p05)} e ${fmtMetros(p95)})`}
          {h.horizonte_horas === 0 && ' medido'}
        </p>
      </header>
      {h.horizonte_horas === 168 && <Recado tom="atencao">Confiança baixa: em 7 dias a previsão erra bastante. Use só como tendência.</Recado>}
      <div className="grid sm:grid-cols-2 gap-gutter-md grow">
        {cenarios.map((c) => {
          const p = h.cenarios[c];
          if (!p) return null;
          const n = domicilios(h, c);
          const nomes = bairros[p.previsao_id];
          const link = `#mapa-de-risco?h=${h.horizonte_horas}&c=${c}`;
          const emDestaque = destaque === c;
          return (
            <section
              key={c}
              aria-label={`${prazo}: ${PERGUNTA[c] ?? rotuloCenario(c)}`}
              className={`rounded border p-gutter-md flex flex-col gap-gutter-sm min-w-0 ${emDestaque ? 'border-2 border-light-primary bg-light-surface-container-low' : 'border-light-surface-variant'}`}
            >
              <h3 className="font-headline text-label-md text-light-on-surface-variant">
                {PERGUNTA[c] ?? rotuloCenario(c)} {PERGUNTA[c] && `(${c})`}
                {emDestaque && <span className="block text-light-primary">Estado informado agora</span>}
              </h3>
              <p className="font-body text-body-lg text-light-on-surface">
                <strong className="first-letter:uppercase inline-block">{casas(n)}</strong>
                {n !== null && n >= 1 && `${emBairros(nomes?.length ?? null)}${c === 'D' && comBombasParadas === null ? ' (pior caso)' : ''}`}
              </p>
              {c === 'D' && comBombasParadas !== null && <p className="font-body text-body-md">Se as bombas também pararem (F): {casas(comBombasParadas)}, por causa da chuva prevista.</p>}
              {!!nomes?.length && (
                <p className="font-body text-body-md">
                  {nomes.slice(0, MOSTRAR).join(', ')}{nomes.length > MOSTRAR && ` e mais ${nomes.length - MOSTRAR}`}.{' '}
                </p>
              )}
              <a href={link} className="font-body text-body-md underline text-light-primary min-h-8 inline-flex items-center self-start">Ver no mapa</a>
              <div className="mt-auto flex flex-wrap items-center gap-gutter-sm">
                <Selo className={p.previsao_id === publicada || p.derivada_id === publicada && publicada !== null ? 'bg-light-primary text-light-on-primary' : CLASSE_STATUS[p.status]}>
                  {publicada !== null && (p.previsao_id === publicada || p.derivada_id === publicada) ? 'Publicada' : NOME_STATUS[p.status]}
                </Selo>
                <button type="button" className={p.status === 'pendente' ? BOTAO.primario : BOTAO.secundario} onClick={() => onAbrir(p.previsao_id, c)}
                  aria-label={`${p.status === 'pendente' ? 'Conferir e decidir' : 'Ver detalhes'}: ${prazo}, ${PERGUNTA[c] ?? rotuloCenario(c)}`}>
                  {p.status === 'pendente' ? 'Conferir e decidir' : 'Ver detalhes'}
                </button>
              </div>
            </section>
          );
        })}
      </div>
    </Cartao>
  );
}
