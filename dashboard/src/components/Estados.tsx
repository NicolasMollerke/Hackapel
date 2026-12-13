import type { ReactNode } from 'react';

import type { ErroApi } from '../services/api';
import { API_URL } from '../services/api';
import { CLASSE_CARTAO } from './Cartao';

function Bloco({ className }: { className: string }) {
  return <div className={`${CLASSE_CARTAO} animate-pulse ${className}`} aria-hidden="true" />;
}

/** Esqueleto da Visão geral enquanto o resumo carrega. */
export function Esqueleto() {
  return (
    <div className="flex flex-col gap-gutter-lg" role="status" aria-label="Carregando o painel">
      <div className="h-12 w-1/2 rounded bg-light-surface-container-low animate-pulse" />
      <section className="grid grid-cols-4 gap-gutter-lg">
        {[0, 1, 2, 3].map((i) => (
          <Bloco key={i} className="h-40" />
        ))}
      </section>
      <section className="grid grid-cols-12 gap-gutter-lg">
        <Bloco className="col-span-7 h-80" />
        <Bloco className="col-span-5 h-80" />
      </section>
      <section className="grid grid-cols-12 gap-gutter-lg">
        <Bloco className="col-span-6 h-72" />
        <Bloco className="col-span-6 h-72" />
      </section>
    </div>
  );
}

type Mensagem = { icone: string; titulo: string; children: ReactNode };

function Aviso({ icone, titulo, children }: Mensagem) {
  return (
    <div className={`${CLASSE_CARTAO} flex flex-col items-start gap-gutter-md max-w-2xl`}>
      <span className="material-symbols-outlined text-headline-lg text-light-primary" aria-hidden="true">
        {icone}
      </span>
      <h2 className="font-headline text-headline-md text-light-on-surface">{titulo}</h2>
      {children}
    </div>
  );
}

export function ErroConexao({ erro, onTentar }: { erro: ErroApi; onTentar: () => void }) {
  return (
    <Aviso icone="cloud_off" titulo="Não foi possível falar com o servidor">
      <p className="font-body text-body-md text-light-on-surface-variant">
        {erro.message}. Confira se a API está rodando em <code className="font-mono">{API_URL}</code>.
      </p>
      <button
        type="button"
        onClick={onTentar}
        className="min-h-10 px-gutter-md py-gutter-xs bg-light-primary text-light-on-primary rounded font-headline text-label-md inline-flex items-center gap-gutter-xs hover:bg-light-primary-container"
      >
        <span className="material-symbols-outlined text-label-lg" aria-hidden="true">
          refresh
        </span>
        Tentar de novo
      </button>
    </Aviso>
  );
}

export function SemExecucao({ onTentar }: { onTentar: () => void }) {
  return (
    <Aviso icone="model_training" titulo="Nenhuma execução do modelo ainda">
      <p className="font-body text-body-md text-light-on-surface-variant">
        O painel mostra a última rodada do modelo MARÉ. Rode o modelo na pasta <code className="font-mono">backend</code>{' '}
        (ou dispare o workflow “MARÉ diário” no GitHub Actions):
      </p>
      <pre className="w-full rounded bg-light-surface-container-low border border-light-outline-variant p-gutter-md font-mono text-mono-md text-light-on-surface overflow-x-auto">
        python -m scripts.rodar_mare --regua 2.0
      </pre>
      <button
        type="button"
        onClick={onTentar}
        className="min-h-10 px-gutter-md py-gutter-xs rounded border border-light-primary bg-light-surface-container-lowest text-light-primary font-headline text-label-md inline-flex items-center hover:bg-light-surface-container"
      >
        Tentar de novo
      </button>
    </Aviso>
  );
}
