import { useState } from 'react';

import { useCarregar } from '../hooks/useCarregar';
import { fmtDataHora, fmtInteiro, fmtMetros, numero } from '../lib/formato';
import { acaoPorProfundidade, CLASSE_ACAO, NOME_ACAO, NOME_CENARIO } from '../lib/risco';
import { getImpactosBairro, getPrevisaoAtual, type Cenario } from '../services/api';
import { Cartao } from './Cartao';

const MAX_LINHAS = 10;

async function carregarBairros(cenario: Cenario) {
  const atual = await getPrevisaoAtual(cenario, 0);
  const bairros = await getImpactosBairro(atual.previsao.id);
  return { atual, bairros };
}

/** Bairros mais atingidos HOJE no cenário escolhido (impactos-bairro da previsão atual). */
/** `atualizacao` muda quando alguma previsão é revisada (recarrega o status de validação). */
export function TabelaBairros({ atualizacao }: { atualizacao: number }) {
  const [cenario, setCenario] = useState<Cenario>('resiste');
  const { dados, erro, carregando } = useCarregar(() => carregarBairros(cenario), [cenario, atualizacao]);

  const botao = (valor: Cenario) => (
    <button
      type="button"
      aria-pressed={cenario === valor}
      onClick={() => setCenario(valor)}
      className={
        cenario === valor
          ? 'min-h-10 px-gutter-md rounded bg-light-primary text-light-on-primary font-headline text-label-md'
          : 'min-h-10 px-gutter-md rounded text-light-on-surface font-headline text-label-md hover:bg-light-surface-container'
      }
    >
      {NOME_CENARIO[valor]}
    </button>
  );

  return (
    <Cartao className="col-span-6 flex flex-col gap-gutter-md">
      <header className="flex items-center justify-between gap-gutter-sm">
        <h2 className="font-headline text-title-lg text-light-on-surface">Bairros mais atingidos</h2>
        <span className="px-gutter-sm py-gutter-xs rounded-full bg-light-surface-container text-light-primary font-headline text-label-sm">
          Cenário: {NOME_CENARIO[cenario]}
        </span>
      </header>

      <div className="w-full overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-light-outline-variant text-light-on-surface-variant">
              <th className="py-gutter-sm pr-gutter-md font-headline text-label-md">Bairro</th>
              <th className="py-gutter-sm px-gutter-md font-headline text-label-md">Domicílios atingidos</th>
              <th className="py-gutter-sm px-gutter-md font-headline text-label-md">Profundidade média</th>
              <th className="py-gutter-sm pl-gutter-md font-headline text-label-md">Ação recomendada</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-light-surface-variant">
            {carregando &&
              [0, 1, 2].map((i) => (
                <tr key={i}>
                  <td colSpan={4} className="py-gutter-md">
                    <div className="h-5 rounded bg-light-surface-container-low animate-pulse" />
                  </td>
                </tr>
              ))}
            {!carregando && erro && (
              <tr>
                <td colSpan={4} className="py-gutter-md font-body text-body-md text-light-on-surface-variant">
                  {erro.status === 404 ? 'Nenhuma previsão do modelo para hoje.' : `Não foi possível carregar: ${erro.message}`}
                </td>
              </tr>
            )}
            {!carregando && dados?.bairros.length === 0 && (
              <tr>
                <td colSpan={4} className="py-gutter-md font-body text-body-md text-light-on-surface-variant">
                  Nenhum bairro atingido neste cenário.
                </td>
              </tr>
            )}
            {!carregando &&
              dados?.bairros.slice(0, MAX_LINHAS).map((b) => {
                const prof = numero(b.prof_media_m);
                const acao = prof === null ? null : acaoPorProfundidade(prof);
                return (
                  <tr key={b.bairro}>
                    <td className="py-gutter-md pr-gutter-md font-headline text-title-md text-light-on-surface">{b.bairro}</td>
                    <td className="py-gutter-md px-gutter-md font-mono text-mono-md text-light-on-surface tabular-nums">
                      {fmtInteiro(b.domicilios)}
                    </td>
                    <td className="py-gutter-md px-gutter-md font-mono text-mono-md text-light-on-surface tabular-nums">
                      {fmtMetros(prof)}
                    </td>
                    <td className="py-gutter-md pl-gutter-md">
                      {acao && (
                        <span className={`px-gutter-sm py-gutter-xs rounded-full ${CLASSE_ACAO[acao]} font-headline text-label-sm shrink-0 whitespace-nowrap`}>
                          {NOME_ACAO[acao]}
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
          </tbody>
        </table>
      </div>

      {dados && (
        <span className="font-body text-label-sm text-light-on-surface-variant">
          Rodada de {fmtDataHora(dados.atual.execucao.iniciada_em)} ·{' '}
          {dados.atual.validada ? 'previsão validada' : 'aguardando validação'}
          {dados.bairros.length > MAX_LINHAS ? ` · ${dados.bairros.length - MAX_LINHAS} bairros a mais` : ''}
        </span>
      )}

      <div className="pt-gutter-sm border-t border-light-outline-variant flex items-center justify-between gap-gutter-md">
        <span className="font-headline text-label-md text-light-on-surface-variant">Cenário exibido:</span>
        <div
          role="group"
          aria-label="Selecionar cenário do dique"
          className="inline-flex rounded border border-light-outline p-gutter-xs bg-light-surface-container-low gap-gutter-xs"
        >
          {botao('resiste')}
          {botao('falha')}
        </div>
      </div>
    </Cartao>
  );
}
