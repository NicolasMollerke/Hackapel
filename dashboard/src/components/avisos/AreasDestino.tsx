import { useMemo, useState, type ReactNode } from 'react';

import { fmtHectares } from '../../lib/avisos';
import { rotuloCenario, rotuloHoras } from '../../lib/cenarios';
import { BOTAO, CAMPO } from '../../lib/estilos';
import { CLASSE_ACAO, NOME_ACAO } from '../../lib/risco';
import type { AreaSugerida, Microrregiao, Previsao } from '../../services/api';
import { CLASSE_CARTAO } from '../Cartao';
import { MapaAreas } from './MapaAreas';

type Props = {
  previsoes: Previsao[] | null; // aprovadas
  previsaoId: number | null;
  onPrevisao: (id: number | null) => void;
  sugeridas: AreaSugerida[] | null;
  carregandoSugeridas: boolean;
  microrregioes: Microrregiao[] | null;
  selecionadas: Set<number>;
  onAlternar: (id: number) => void;
  onMarcarSugeridas: () => void;
  onLimpar: () => void;
};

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
  const [noMapa, setNoMapa] = useState(false);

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
            Microrregiões que recebem o aviso no app. Só uma previsão aprovada pode sugerir áreas.
          </p>
        </div>
        <label className="flex flex-col gap-gutter-xs">
          <span className="font-headline text-label-md text-light-on-surface">Previsão de referência</span>
          <select value={props.previsaoId ?? ''} onChange={(e) => props.onPrevisao(Number(e.target.value) || null)} className={CAMPO}>
            <option value="">Nenhuma: aviso manual</option>
            {(props.previsoes ?? []).map((p) => (
              <option key={p.id} value={p.id}>
                #{p.id} · {rotuloHoras(p.horizonte_horas)} · {rotuloCenario(p.cenario)}{p.previsao_origem_id ? ' (ajustada)' : ''}
              </option>
            ))}
          </select>
          {props.previsoes?.length === 0 && (
            <span className="font-body text-label-md text-light-on-surface-variant">
              Nenhuma previsão aprovada. <a href="#validar-previsoes" className="underline">Validar previsões</a>
            </span>
          )}
        </label>
      </header>

      <button type="button" aria-expanded={noMapa} onClick={() => setNoMapa((m) => !m)} className={`${BOTAO.secundario} self-start`}>
        {noMapa ? 'Fechar o mapa' : 'Escolher no mapa'}
      </button>
      {noMapa && <MapaAreas selecionadas={selecionadas} onAlternar={onAlternar} />}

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

      {props.previsaoId === null ? (
        <p className="font-body text-body-md text-light-on-surface-variant">
          Aviso manual: escolha as áreas pela busca abaixo e escreva a justificativa.
        </p>
      ) : props.carregandoSugeridas && !sugeridas ? (
        <div className="grid sm:grid-cols-2 gap-gutter-sm" aria-label="Carregando áreas sugeridas">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="h-20 rounded bg-light-surface-container-low animate-pulse" />
          ))}
        </div>
      ) : sugeridas && sugeridas.length === 0 ? (
        <p className="font-body text-body-md text-light-on-surface-variant">
          A mancha desta previsão não atinge nenhuma microrregião.
        </p>
      ) : (
        <div className="grid sm:grid-cols-2 gap-gutter-sm">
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
          <div className="grid sm:grid-cols-2 gap-gutter-sm max-h-72 overflow-y-auto">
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
