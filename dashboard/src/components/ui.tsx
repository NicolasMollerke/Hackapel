import type { ReactNode } from 'react';

import { BOTAO } from '../lib/estilos';
import type { ErroApi } from '../services/api';
import { CLASSE_CARTAO } from './Cartao';

/** Título da tela, com ações à direita. */
export function Cabecalho({ titulo, texto, children }: { titulo: string; texto?: string; children?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-gutter-md">
      <div className="flex flex-col gap-gutter-xs min-w-0">
        <h1 className="font-headline text-headline-lg text-light-on-surface">{titulo}</h1>
        {texto && <p className="font-body text-body-md text-light-on-surface-variant max-w-3xl">{texto}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-gutter-sm">{children}</div>}
    </div>
  );
}

const TOM = {
  info: { classe: 'bg-light-surface-container-low text-light-on-surface border-light-outline-variant', icone: 'info' },
  atencao: { classe: 'bg-risk-attention-container text-on-risk-attention-container border-risk-attention', icone: 'warning' },
  erro: { classe: 'bg-risk-evacuate-container text-on-risk-evacuate-container border-risk-evacuate', icone: 'error' },
  ok: { classe: 'bg-risk-normal-container text-on-risk-normal-container border-risk-normal', icone: 'check_circle' },
};

export function Recado({ tom = 'info', children }: { tom?: keyof typeof TOM; children: ReactNode }) {
  return (
    <div
      role={tom === 'erro' ? 'alert' : 'status'}
      className={`rounded border px-gutter-md py-gutter-sm flex items-start gap-gutter-sm font-body text-body-md ${TOM[tom].classe}`}
    >
      <span className="material-symbols-outlined text-title-lg shrink-0 mt-0.5" aria-hidden="true">{TOM[tom].icone}</span>
      <div className="min-w-0">{children}</div>
    </div>
  );
}

export function Campo({ rotulo, ajuda, children }: { rotulo: string; ajuda?: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-gutter-xs min-w-0">
      <span className="font-headline text-label-md text-light-on-surface">{rotulo}</span>
      {children}
      {ajuda && <span className="font-body text-label-sm text-light-on-surface-variant">{ajuda}</span>}
    </label>
  );
}

export function Selo({ className, children }: { className: string; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center px-gutter-sm py-gutter-xs rounded-full font-headline text-label-sm whitespace-nowrap ${className}`}>
      {children}
    </span>
  );
}

export function Vazio({ icone = 'inbox', titulo, children }: { icone?: string; titulo: string; children?: ReactNode }) {
  return (
    <div className={`${CLASSE_CARTAO} flex flex-col items-start gap-gutter-sm`}>
      <span className="material-symbols-outlined text-headline-lg text-light-primary" aria-hidden="true">{icone}</span>
      <h2 className="font-headline text-title-lg text-light-on-surface">{titulo}</h2>
      {children && <div className="font-body text-body-md text-light-on-surface-variant">{children}</div>}
    </div>
  );
}

type EstadoCarga = { dados: unknown; erro: ErroApi | null; carregando: boolean; recarregar: () => void };

/** Carregando, erro com "tentar de novo" ou o conteúdo. Se só a atualização falhou, o conteúdo continua. */
export function Carga({ carga, altura = 'h-64', children }: { carga: EstadoCarga; altura?: string; children: ReactNode }) {
  const falhou = !!carga.erro && !carga.carregando;
  const recado = falhou && (
    <Recado tom={carga.dados === null ? 'erro' : 'atencao'}>
      <span className="flex flex-wrap items-center gap-gutter-md">
        {carga.dados === null ? 'Não foi possível carregar' : 'Não foi possível atualizar; estes são os últimos dados recebidos'}: {carga.erro?.message}.
        <button type="button" onClick={carga.recarregar} className={BOTAO.secundario}>Tentar de novo</button>
      </span>
    </Recado>
  );
  if (recado && carga.dados === null) return recado;
  if (carga.dados === null) {
    return <div role="status" aria-label="Carregando" className={`${CLASSE_CARTAO} ${altura} animate-pulse`} />;
  }
  return <>{recado}{children}</>;
}
