export type Tela =
  | 'visao-geral'
  | 'validar-previsoes'
  | 'regua-canal'
  | 'tempo-severo'
  | 'avisos-publicados'
  | 'historico';

/** Itens do menu lateral, na ordem do protótipo. */
export const ITENS_MENU: { tela: Tela; rotulo: string; icone: string }[] = [
  { tela: 'visao-geral', rotulo: 'Visão geral', icone: 'dashboard' },
  { tela: 'validar-previsoes', rotulo: 'Validar previsões', icone: 'fact_check' },
  { tela: 'regua-canal', rotulo: 'Régua do canal', icone: 'water' },
  { tela: 'tempo-severo', rotulo: 'Tempo severo', icone: 'thunderstorm' },
  { tela: 'avisos-publicados', rotulo: 'Avisos publicados', icone: 'campaign' },
  { tela: 'historico', rotulo: 'Histórico', icone: 'history' },
];

export const TELAS = ITENS_MENU.map((i) => i.tela);
export const ROTULO_TELA = Object.fromEntries(ITENS_MENU.map((i) => [i.tela, i.rotulo])) as Record<Tela, string>;
