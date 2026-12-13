import { createContext, useContext } from 'react';

export type Perfil = 'consulta' | 'revisao' | 'publicacao' | 'administracao';
export type Agente = { id: number; usuario: string; nome: string; perfil: Perfil };

const ORDEM: Perfil[] = ['consulta', 'revisao', 'publicacao', 'administracao'];
export const NOME_PERFIL: Record<Perfil, string> = {
  consulta: 'Consulta',
  revisao: 'Revisão',
  publicacao: 'Publicação',
  administracao: 'Administração',
};

// sessionStorage: a sessão acaba quando a aba fecha.
const CHAVE = 'pluvigia:sessao';

export const lerToken = (): string | null => sessionStorage.getItem(CHAVE);
export function guardarToken(token: string | null) {
  if (token) sessionStorage.setItem(CHAVE, token);
  else sessionStorage.removeItem(CHAVE);
}
export function cabecalhoDaSessao(): Record<string, string> {
  const token = lerToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/** Só esconde botões: quem decide é a API. */
export const pode = (agente: Agente, minimo: Perfil) => ORDEM.indexOf(agente.perfil) >= ORDEM.indexOf(minimo);

export const ContextoAgente = createContext<Agente | null>(null);

export function useAgente(): Agente {
  const agente = useContext(ContextoAgente);
  if (!agente) throw new Error('useAgente fora da sessão');
  return agente;
}
