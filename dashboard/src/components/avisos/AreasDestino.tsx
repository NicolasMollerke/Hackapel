import { useMemo, useState, type ReactNode } from 'react';

import { fmtHectares } from '../../lib/avisos';
import { rotuloHorizonte } from '../../lib/formato';
import { CLASSE_ACAO, NOME_ACAO, NOME_CENARIO } from '../../lib/risco';
import type { AreaSugerida, Cenario, Microrregiao } from '../../services/api';
import { CLASSE_CARTAO } from '../Cartao';

type Props = {
  horizontes: number[];
  horizonte: number;
  onHorizonte: (h: number) => void;
  cenario: Cenario;
  onCenario: (c: Cenario) => void;
  sugeridas: AreaSugerida[] | null;
  carregandoSugeridas: boolean;
  semPrevisao: boolean;
  microrregioes: Microrregiao[] | null;
  selecionadas: Set<number>;
  onAlternar: (id: number) => void;
  onMarcarSugeridas: () => void;
  onLimpar: () => void;
};

const CLASSE_ALTERNADOR = 'inline-flex rounded border border-light-outline p-gutter-xs bg-light-surface-container-low gap-gutter-xs shrink-0';

function botaoAlternador(ativo: boolean) {
  return `min-h-10 px-gutter-md rounded font-headline text-label-md ${
    ativo ? 'bg-light-primary text-light-on-primary' : 'text-light-on-surface hover:bg-light-surface-container'
  }`;
}

function Item({ nome, detalhe, marcado, onAlternar, extra }: {
  nome: string;
  detalhe: string;
  marcado: boolean;
  onAlternar: () => void;
  extra?: ReactNode;
}) {
  return (
    <label
      className={`p-gutter-md rounded border flex items-start gap-gutter-sm cursor-pointer ${
        marcado ? 'border-light-primary bg-light-surface-container-low' : 'border-light-outline-variant bg-light-surface-container-lowest'
      }`}
    >
      <input type="checkbox" checked={marcado} onChange={onAlternar} className="mt-1 accent-light-primary" />
      <span className="flex flex-col gap-gutter-xs min-w-0">
        <span className="font-headline text-title-md text-light-on-surface">{nome}</span>
        <span className="font-mono text-label-sm text-light-on-surface-variant tabular-nums">{detalhe}</span>
        {extra}
      </span>
    </label>
  );
}

/** Bloco 2: microrregiões que recebem o aviso (sugeridas pela mancha da previsão + busca entre todas). */
export function AreasDestino(props: Props) {
  const { sugeridas, microrregioes, selecionadas, onAlternar } = props;
  const [busca, setBusca] = useState('');

  const idsSugeridos = useMemo(() => new Set((sugeridas ?? []).map((s) => s.id)), [sugeridas]);
  const outras = useMemo(() => {
    const termo = busca.trim().toLocaleLowerCase('pt-BR');
    return (microrregioes ?? []).filter(
      (m) =>
        !idsSugeridos.has(m.id) &&
        (selecionadas.has(m.id) ||
          (termo.length > 0 &&
            `${m.nome} ${m.macrorregiao} ${m.codigo}`.toLocaleLowerCase('pt-BR').includes(termo))),
    );
  }, [microrregioes, idsSugeridos, selecionadas, busca]);

  return (
    <article className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
      <header className="flex flex-col gap-gutter-md">
        <div className="flex flex-col gap-gutter-xs">
          <h2 className="font-headline text-title-lg text-light-on-surface">2. Áreas de destino</h2>
          <p className="font-body text-body-md text-light-on-surface-variant">
            Microrregiões que recebem o aviso no app. As sugeridas vêm da mancha da previsão escolhida.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-gutter-sm">
          <span className="font-headline text-label-md text-light-on-surface">Previsão de</span>
          <div role="group" aria-label="Dia da previsão" className={CLASSE_ALTERNADOR}>
            {props.horizontes.map((h) => (
              <button key={h} type="button" aria-pressed={props.horizonte === h} onClick={() => props.onHorizonte(h)} className={botaoAlternador(props.horizonte === h)}>
                {rotuloHorizonte(h)}
              </button>
            ))}
          </div>
          <div role="group" aria-label="Cenário do dique" className={CLASSE_ALTERNADOR}>
            {(['resiste', 'falha'] as Cenario[]).map((c) => (
              <button key={c} type="button" aria-pressed={props.cenario === c} onClick={() => props.onCenario(c)} className={botaoAlternador(props.cenario === c)}>
                {NOME_CENARIO[c]}
              </button>
            ))}
          </div>
        </div>
      </header>

      <div className="flex items-center justify-between gap-gutter-sm">
        <span className="font-headline text-label-md text-light-on-surface">
          Sugeridas pela previsão {sugeridas ? `(${sugeridas.length})` : ''}
        </span>
        <div className="flex gap-gutter-sm">
          <button type="button" onClick={props.onMarcarSugeridas} disabled={!sugeridas?.length} className="min-h-10 px-gutter-md rounded border border-light-outline text-light-primary font-headline text-label-md hover:bg-light-surface-container-low disabled:opacity-50">
            Marcar sugeridas
          </button>
          <button type="button" onClick={props.onLimpar} disabled={selecionadas.size === 0} className="min-h-10 px-gutter-md rounded border border-light-outline text-light-primary font-headline text-label-md hover:bg-light-surface-container-low disabled:opacity-50">
            Limpar
          </button>
        </div>
      </div>

      {props.semPrevisao ? (
        <p className="font-body text-body-md text-light-on-surface-variant">
          Não há previsão do modelo para este dia e cenário. Escolha as áreas pela busca abaixo.
        </p>
      ) : props.carregandoSugeridas && !sugeridas ? (
        <div className="grid grid-cols-2 gap-gutter-sm" aria-label="Carregando áreas sugeridas">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="h-20 rounded bg-light-surface-container-low animate-pulse" />
          ))}
        </div>
      ) : sugeridas && sugeridas.length === 0 ? (
        <p className="font-body text-body-md text-light-on-surface-variant">
          A mancha desta previsão não atinge nenhuma microrregião.
        </p>
      ) : (
        <div className="grid grid-cols-2 gap-gutter-sm">
          {(sugeridas ?? []).map((s) => (
            <Item
              key={s.id}
              nome={s.nome}
              detalhe={`${s.macrorregiao} · ${fmtHectares(s.area_atingida_m2)} na mancha`}
              marcado={selecionadas.has(s.id)}
              onAlternar={() => onAlternar(s.id)}
              extra={
                <span className={`self-start px-gutter-sm py-gutter-xs rounded-full font-headline text-label-sm whitespace-nowrap ${CLASSE_ACAO[s.acao]}`}>
                  Modelo: {NOME_ACAO[s.acao]}
                </span>
              }
            />
          ))}
        </div>
      )}

      <div className="flex flex-col gap-gutter-sm pt-gutter-sm border-t border-light-surface-variant">
        <label className="flex flex-col gap-gutter-xs">
          <span className="font-headline text-label-md text-light-on-surface">Outras microrregiões</span>
          <input
            type="search"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
            placeholder={microrregioes ? `Buscar entre ${microrregioes.length} microrregiões` : 'Carregando microrregiões…'}
            className="min-h-[44px] w-full rounded border border-light-outline bg-light-surface-container-lowest px-gutter-md font-body text-body-md text-light-on-surface"
          />
        </label>
        {outras.length > 0 && (
          <div className="grid grid-cols-2 gap-gutter-sm max-h-72 overflow-y-auto">
            {outras.map((m) => (
              <Item key={m.id} nome={m.nome} detalhe={m.macrorregiao} marcado={selecionadas.has(m.id)} onAlternar={() => onAlternar(m.id)} />
            ))}
          </div>
        )}
        {busca.trim() && outras.every((m) => selecionadas.has(m.id)) && (
          <p className="font-body text-label-md text-light-on-surface-variant">Nenhuma microrregião encontrada para “{busca}”.</p>
        )}
      </div>
    </article>
  );
}
