# Progresso da central da Defesa Civil

Branch `feature/central-defesa-civil`, a partir de `dev` (`d26e522`). Cada fase tem uma tag `demo-faseN`.

| Fase (tag) | O que entrou | Pendente | Como testar |
|---|---|---|---|
| 1 (`demo-fase1`) | Barra de status definida só em `_layout.tsx`; cabeçalho do app separa hora do aparelho, sincronização e horário dos dados; nome PluVigia Pelotas e favicon próprio; menu da dashboard em grupos, com gaveta em tela estreita; fontes e ícones locais; Leaflet removido; 2 avisos de lint corrigidos | App sem `tsc`/lint nem teste em aparelho (dependências não instaladas). O menu só lista telas que já existem; as novas entram com cada fase | `cd dashboard && npm run build && npm run lint` |
| 2 (`demo-fase2`) | Falhas separadas por etapa e fonte real registrada; leitura recente × leitura da previsão; v2 inteiro (9 prazos, A–G, P05/P50/P95, microrregiões, infraestrutura); manchas por chave exata, sem a colisão de 1,02/1,03 m; perfis com login; revisão por previsão com ajuste recalculado; publicação separada com validade e retirada; avisos com rascunho e confirmação; app lê só `/publico/mapa` com cache validado; limpeza preserva decisões e pares do aprendizado | Migration e SQL de PostGIS nunca rodaram em PostgreSQL real. App sem `tsc`, lint nem aparelho (só as regras puras foram testadas). Workflow não executado | `cd backend && .venv/bin/python -m pytest -q`; `cd frontend && node --test "testes/*.test.ts"`; na dashboard: Validar previsões → ajustar +48 h D → Mapa público → publicar → Avisos |
| 3 (`demo-fase3`) | `./start-local.sh`: banco SQLite persistente, API 8000, dashboard 5173, parada só do que iniciou, recusa porta ocupada e banco que não seja o local | — | `./start-local.sh`, depois `./start-local.sh --parar` |
