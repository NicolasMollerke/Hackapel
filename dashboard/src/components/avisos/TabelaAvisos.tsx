import { useState } from 'react';

import { listaDeNomes, situacaoDoAviso, type SituacaoAviso } from '../../lib/avisos';
import { fmtDataHora } from '../../lib/formato';
import { CLASSE_ACAO, NOME_ACAO } from '../../lib/risco';
import type { Aviso } from '../../services/api';
import { CLASSE_CARTAO } from '../Cartao';

const SITUACAO: Record<SituacaoAviso, { rotulo: string; classe: string }> = {
  em_vigor: { rotulo: 'No app', classe: 'text-risk-normal' },
  encerrado: { rotulo: 'Encerrado', classe: 'text-light-on-surface-variant' },
  expirado: { rotulo: 'Expirado', classe: 'text-light-on-surface-variant' },
};

type Props = {
  titulo: string;
  avisos: Aviso[];
  encerrando: number | null;
  onEncerrar: (id: number) => void;
  podeEncerrar: boolean;
};

/** Avisos em vigor no app e os publicados hoje (GET /alertas). */
export function TabelaAvisos({ titulo, avisos, encerrando, onEncerrar, podeEncerrar }: Props) {
  const [confirmar, setConfirmar] = useState<number | null>(null);
  const emVigor = avisos.filter((a) => situacaoDoAviso(a) === 'em_vigor').length;

  return (
    <article className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
      <header className="flex items-center justify-between gap-gutter-sm">
        <h2 className="font-headline text-title-lg text-light-on-surface">{titulo}</h2>
        <span className="font-body text-label-sm text-light-on-surface-variant tabular-nums">
          {emVigor} {emVigor === 1 ? 'ativo' : 'ativos'} no aplicativo
        </span>
      </header>

      {avisos.length === 0 ? (
        <p className="font-body text-body-md text-light-on-surface-variant">Nenhum aviso nesta lista.</p>
      ) : (
        <div className="w-full overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-light-outline-variant text-light-on-surface-variant">
                <th className="py-gutter-sm pr-gutter-md font-headline text-label-md">Publicado</th>
                <th className="py-gutter-sm px-gutter-md font-headline text-label-md">Nível</th>
                <th className="py-gutter-sm px-gutter-md font-headline text-label-md">Áreas</th>
                <th className="py-gutter-sm px-gutter-md font-headline text-label-md">Título</th>
                <th className="py-gutter-sm px-gutter-md font-headline text-label-md">Vigência</th>
                <th className="py-gutter-sm px-gutter-md font-headline text-label-md">Status</th>
                <th className="py-gutter-sm pl-gutter-md font-headline text-label-md text-right">Ação</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-light-surface-variant">
              {avisos.map((a) => {
                const situacao = situacaoDoAviso(a);
                return (
                  <tr key={a.id}>
                    <td className="py-gutter-md pr-gutter-md font-body text-body-md text-light-on-surface tabular-nums whitespace-nowrap">
                      {fmtDataHora(a.publicado_em)}
                    </td>
                    <td className="py-gutter-md px-gutter-md">
                      {a.acao_mais_grave ? (
                        <span className={`px-gutter-sm py-gutter-xs rounded-full font-headline text-label-sm whitespace-nowrap ${CLASSE_ACAO[a.acao_mais_grave]}`}>
                          {NOME_ACAO[a.acao_mais_grave]}
                        </span>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td className="py-gutter-md px-gutter-md font-body text-body-md text-light-on-surface" title={a.microrregioes.map((m) => m.nome).join(', ')}>
                      {listaDeNomes(a.microrregioes.map((m) => m.nome)) || '—'}
                    </td>
                    <td className="py-gutter-md px-gutter-md font-headline text-title-md text-light-on-surface">
                      {a.titulo}
                      {a.origem === 'demonstracao' && (
                        <span className="ml-gutter-sm px-gutter-sm py-gutter-xs rounded-full bg-light-surface-container text-light-primary font-headline text-label-sm align-middle">
                          Demonstração
                        </span>
                      )}
                    </td>
                    <td className="py-gutter-md px-gutter-md font-body text-label-sm text-light-on-surface-variant tabular-nums whitespace-nowrap">
                      {a.expira_em ? `até ${fmtDataHora(a.expira_em)}` : 'sem prazo'}
                    </td>
                    <td className={`py-gutter-md px-gutter-md font-headline text-label-md ${SITUACAO[situacao].classe}`}>{SITUACAO[situacao].rotulo}</td>
                    <td className="py-gutter-md pl-gutter-md text-right whitespace-nowrap">
                      {podeEncerrar && situacao === 'em_vigor' &&
                        (confirmar === a.id ? (
                          <span className="inline-flex gap-gutter-xs">
                            <button type="button" disabled={encerrando === a.id} onClick={() => onEncerrar(a.id)} className="min-h-10 px-gutter-md rounded bg-risk-evacuate text-on-risk-evacuate font-headline text-label-md disabled:opacity-60">
                              {encerrando === a.id ? 'Encerrando…' : 'Confirmar'}
                            </button>
                            <button type="button" onClick={() => setConfirmar(null)} className="min-h-10 px-gutter-md rounded border border-light-outline text-light-primary font-headline text-label-md">
                              Cancelar
                            </button>
                          </span>
                        ) : (
                          <button type="button" onClick={() => setConfirmar(a.id)} className="min-h-10 px-gutter-md rounded border border-light-outline bg-light-surface-container-lowest text-light-primary font-headline text-label-md hover:bg-light-surface-container">
                            Encerrar
                          </button>
                        ))}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </article>
  );
}
