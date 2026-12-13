# Progresso da central da Defesa Civil

Branch `feature/central-defesa-civil`, a partir de `dev` (`d26e522`). Cada fase tem uma tag `demo-faseN`.

| Fase (tag) | O que entrou | Pendente | Como testar |
|---|---|---|---|
| 1 (`demo-fase1`) | Barra de status definida só em `_layout.tsx`; cabeçalho do app separa hora do aparelho, sincronização e horário dos dados; nome PluVigia Pelotas e favicon próprio; menu da dashboard em grupos, com gaveta em tela estreita; fontes e ícones locais; Leaflet removido; 2 avisos de lint corrigidos | App sem `tsc`/lint nem teste em aparelho (dependências não instaladas). O menu só lista telas que já existem; as novas entram com cada fase | `cd dashboard && npm run build && npm run lint` |
