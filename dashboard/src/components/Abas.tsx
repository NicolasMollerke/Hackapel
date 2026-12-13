/** Troca de seção dentro de uma tela. */
export function Abas<T extends string>({ abas, atual, onMudar, rotulo }: { abas: Record<T, string>; atual: T; onMudar: (a: T) => void; rotulo: string }) {
  return (
    <div role="group" aria-label={rotulo} className="flex gap-gutter-xs overflow-x-auto border-b border-light-outline-variant">
      {(Object.keys(abas) as T[]).map((a) => (
        <button
          key={a}
          type="button"
          aria-pressed={a === atual}
          onClick={() => onMudar(a)}
          className={`min-h-11 px-gutter-md whitespace-nowrap font-headline text-label-md border-b-4 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-light-primary ${a === atual ? 'border-light-primary text-light-primary' : 'border-transparent text-light-on-surface-variant hover:bg-light-surface-container-low'}`}
        >
          {abas[a]}
        </button>
      ))}
    </div>
  );
}
