export type Grupo = 'Monitoramento' | 'Operações' | 'Inteligência' | 'Sistema';

type Item = { tela: string; rotulo: string; icone: string; grupo: Grupo };

/**
 * Itens do menu lateral, por grupo. Cada `tela` é o #hash da URL: não renomeie uma já
 * publicada, para não quebrar favoritos. Só entram telas que existem em App.tsx.
 */
export const ITENS_MENU = [
  { tela: 'visao-geral', rotulo: 'Visão geral', icone: 'dashboard', grupo: 'Monitoramento' },
  { tela: 'mapa-de-risco', rotulo: 'Mapa de risco', icone: 'map', grupo: 'Monitoramento' },
  { tela: 'regua-do-canal', rotulo: 'Régua do canal', icone: 'straighten', grupo: 'Monitoramento' },
  { tela: 'diques', rotulo: 'Diques e bombas', icone: 'water_lux', grupo: 'Monitoramento' },
  { tela: 'tempo-severo', rotulo: 'Tempo severo', icone: 'thunderstorm', grupo: 'Monitoramento' },
  { tela: 'simulacoes', rotulo: 'Simulações', icone: 'compare', grupo: 'Inteligência' },
  { tela: 'aprendizado', rotulo: 'Aprendizado', icone: 'model_training', grupo: 'Inteligência' },
  { tela: 'validar-previsoes', rotulo: 'Validar previsões', icone: 'fact_check', grupo: 'Operações' },
  { tela: 'mapa-publico', rotulo: 'Mapa público', icone: 'public', grupo: 'Operações' },
  { tela: 'avisos-publicados', rotulo: 'Avisos publicados', icone: 'campaign', grupo: 'Operações' },
  { tela: 'ocorrencias', rotulo: 'Ocorrências e SOS', icone: 'sos', grupo: 'Operações' },
  { tela: 'abrigos', rotulo: 'Abrigos', icone: 'night_shelter', grupo: 'Operações' },
  { tela: 'historico', rotulo: 'Histórico', icone: 'history', grupo: 'Sistema' },
  { tela: 'agentes', rotulo: 'Agentes', icone: 'badge', grupo: 'Sistema' },
  { tela: 'configuracoes', rotulo: 'Configurações', icone: 'settings', grupo: 'Sistema' },
] as const satisfies readonly Item[];

export type Tela = (typeof ITENS_MENU)[number]['tela'];

export const GRUPOS: Grupo[] = ['Monitoramento', 'Operações', 'Inteligência', 'Sistema'];
export const TELAS: Tela[] = ITENS_MENU.map((i) => i.tela);
export const ROTULO_TELA = Object.fromEntries(ITENS_MENU.map((i) => [i.tela, i.rotulo])) as Record<Tela, string>;
