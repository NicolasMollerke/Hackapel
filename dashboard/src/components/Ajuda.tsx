import { useEffect, useId, useRef, useState, type ReactNode } from 'react';

/** Botão "?" com uma explicação curta. Abre no clique ou no teclado e fecha com Esc ou clicando fora. */
export function Ajuda({ sobre, children }: { sobre: string; children: ReactNode }) {
  const [aberta, setAberta] = useState(false);
  const id = useId();
  const caixa = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!aberta) return;
    const tecla = (e: KeyboardEvent) => e.key === 'Escape' && setAberta(false);
    const fora = (e: PointerEvent) => !caixa.current?.contains(e.target as Node) && setAberta(false);
    window.addEventListener('keydown', tecla);
    window.addEventListener('pointerdown', fora);
    return () => {
      window.removeEventListener('keydown', tecla);
      window.removeEventListener('pointerdown', fora);
    };
  }, [aberta]);
  return (
    <span ref={caixa} className="inline-flex flex-wrap items-center gap-gutter-sm">
      <button
        type="button"
        aria-expanded={aberta}
        aria-controls={id}
        aria-label={`O que significa: ${sobre}`}
        onClick={() => setAberta((v) => !v)}
        className="min-h-8 min-w-8 rounded-full border border-light-primary bg-light-surface-container-lowest text-light-primary font-headline text-label-md inline-flex items-center justify-center hover:bg-light-surface-container focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-light-primary"
      >
        ?
      </button>
      {aberta && (
        <span id={id} role="note" className="block w-full max-w-xl rounded border border-light-outline-variant bg-light-surface-container-low p-gutter-md font-body text-body-md text-light-on-surface">
          {children}
        </span>
      )}
    </span>
  );
}

const TERMOS: [string, string][] = [
  ['Nível provável (P50)', 'o valor do meio: metade das vezes o canal fica acima dele, metade abaixo.'],
  ['Faixa (P05–P95)', '9 em cada 10 vezes o nível fica dentro dela. Para decidir, olhe o limite alto.'],
  ['Cenário A', 'diques e bombas funcionando como previsto.'],
  ['Cenário D', 'como ficaria se um dique falhasse. É uma hipótese, não a confirmação de uma falha.'],
  ['Cenário G', 'ninguém informou o estado dos diques: só se sabe que fica entre A e D.'],
];

export function Glossario() {
  return (
    <Ajuda sobre="os termos desta tela">
      <dl className="flex flex-col gap-gutter-sm">
        {TERMOS.map(([t, d]) => <div key={t}><dt className="inline font-bold">{t}: </dt><dd className="inline">{d}</dd></div>)}
      </dl>
    </Ajuda>
  );
}
