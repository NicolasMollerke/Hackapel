# Progresso da central da Defesa Civil

Branch `feature/central-defesa-civil`, a partir de `dev` (`d26e522`). Cada fase tem uma tag `demo-faseN`.

| Fase (tag) | O que entrou | Pendente | Como testar |
|---|---|---|---|
| 1 (`demo-fase1`) | Barra de status definida só em `_layout.tsx`; cabeçalho do app separa hora do aparelho, sincronização e horário dos dados; nome PluVigia Pelotas e favicon próprio; menu da dashboard em grupos, com gaveta em tela estreita; fontes e ícones locais; Leaflet removido; 2 avisos de lint corrigidos | App sem `tsc`/lint nem teste em aparelho (dependências não instaladas). O menu só lista telas que já existem; as novas entram com cada fase | `cd dashboard && npm run build && npm run lint` |
| 2 (`demo-fase2`) | Falhas separadas por etapa e fonte real registrada; leitura recente × leitura da previsão; v2 inteiro (9 prazos, A–G, P05/P50/P95, microrregiões, infraestrutura); manchas por chave exata, sem a colisão de 1,02/1,03 m; perfis com login; revisão por previsão com ajuste recalculado; publicação separada com validade e retirada; avisos com rascunho e confirmação; app lê só `/publico/mapa` com cache validado; limpeza preserva decisões e pares do aprendizado | Migration e SQL de PostGIS nunca rodaram em PostgreSQL real. App sem `tsc`, lint nem aparelho (só as regras puras foram testadas). Workflow não executado | `cd backend && .venv/bin/python -m pytest -q`; `cd frontend && node --test "testes/*.test.ts"`; na dashboard: Validar previsões → ajustar +48 h D → Mapa público → publicar → Avisos |
| 3 (`demo-fase3`) | `./start-local.sh`: banco SQLite persistente, API 8000, dashboard 5173, parada só do que iniciou, recusa porta ocupada e banco que não seja o local | — | `./start-local.sh`, depois `./start-local.sh --parar` |
| 4 (`demo-fase4`) | Visão geral com filtros comuns (rodada, prazo, cenário) e curva medida × P05–P95; mapa de risco com profundidade, chance na faixa, domicílios, prédios públicos e o observado em 2024; simulador de dois cenários; diques com fonte e validade, usados na próxima rodada; régua com variação, previsto × medido, suspeitas e CSV; tempo severo com motivo e natureza de cada número | Profundidade média por região só existe em previsão ajustada (a rodada original não grava). Abrigos e ocorrências entram no mapa na fase 5 | `./start-local.sh`, entrar como `admin` e percorrer Monitoramento e Simulações |
| 5 (`demo-fase5`) | Ocorrências e SOS do app à central (fila offline, reenvio sem duplicar, triagem por regras com revisão humana, responsável, histórico); abrigos com vagas, estoque, voluntários e transportes; lista de abrigos no celular; escolha de áreas no mapa e som local nos avisos; histórico, agentes e configurações | App sem `tsc` completo, lint ou teste em aparelho (dependências do Expo não instaladas aqui). Abrigos ainda não aparecem como pontos no mapa do app. Recepção de pedidos vem desligada fora do modo demonstração | `./start-local.sh`, entrar como `admin`, menu Operações e Sistema. App: `cd frontend && node --test "testes/*.test.ts"` |
| 6 (`demo-fase6`) | Tela Aprendizado (ativo, candidato, erro por prazo, viés, cobertura, nível alto, persistência; validação histórica separada da operação); regras de promoção por cheia, com reversão e auditoria; modelo que já viu a resposta não emite; rodar o modelo pela central em segundo plano, um por vez, repetindo só a etapa que pode se resolver; atualização automática, retorno da rede e aviso de nova rodada sem perder o que estava aberto | Treino de candidato exige 30 dias de medições novas: não foi executado de ponta a ponta. Promoção testada só com dados de teste. Rodar o modelo aqui muda os arquivos de `backend/ML/v2/resultados` que estão no git. O livro do aprendizado deste computador é separado do livro do workflow diário | Entrar como `admin`, Inteligência → Aprendizado → Rodar o modelo (cerca de 1,5 min, precisa de internet). `cd backend/ML/v2 && .venv/bin/python -m pytest testes` |
| 7 (`demo-fase7`) | Testes de navegação do app (4 abas, ícones, um cabeçalho, área segura, botões com nome) e da dashboard (menu, hash, links); testes do app e da dashboard no CI; ícones nas abas do app na web; mapa carregado sob demanda | App não foi aberto em aparelho ou simulador, nem passou por `tsc` e lint do Expo aqui. API não foi testada com PostgreSQL/PostGIS: não há nenhum neste computador | Comandos na seção Testes do `README.md` |
| 8 (`demo-fase8`) | Dependências do app instaladas com Node 22; `tsc` e lint do app sem erros; pacotes de iOS e Android gerados; ícones e abas corrigidos na web; SOS, relato sem rede e abrigos testados no navegador | App ainda não aberto em aparelho ou simulador: o mapa nativo continua sem conferência visual | `./start-local.sh` e, em `frontend`: `npx -y -p node@22 -c 'node node_modules/.bin/expo start'` |
| 9 (`demo-fase9`) | Revisão de robustez (branch `feature/robustez-fase9`): SOS repetido vira o mesmo pedido, com toques, histórico e marcas; limite de requisições por IP e aparelho com 429 e Retry-After, sem descartar SOS; Idempotency-Key nas gravações da central; If-Match no abrigo; retirar mapa e encerrar aviso atômicos; login limitado por IP; fila do app com espera crescente e variação; corpo acima de 256 KiB recusado. Detalhes na seção abaixo | Ver "Pendente da fase 9" | `cd backend && .venv/bin/python -m pytest -q tests/test_robustez_*.py`; app e dashboard: `node --test "testes/*.test.ts"`; no navegador: 10 toques no Socorro, um pedido em Ocorrências e SOS |
| 10 (`demo-fase10`) | Etapa 0: a tentativa que falha diz o motivo (pacotes do modelo faltando, última linha de erro); rodada do v2 só entra com 9 prazos × 7 cenários e régua; `GET /capacidades`; Ajustar só ativo quando é possível, com o motivo antes do formulário; rodadas sem régua marcadas "formato antigo" | Ler no Histórico da produção a mensagem exata das 22:50 (ver "Falha das 22:50") | `cd backend && .venv/bin/python -m pytest -q tests/test_capacidades.py tests/test_rodar_mare.py`; Validar previsões, cenário D de uma rodada antiga |
| 11 (`demo-fase11`) | Etapa 1: Validar previsões abre com a situação em uma frase (Normal, Atenção, Alerta, Emergência), um cartão por prazo com e sem a proteção, bairros pelo nome, destaque pelo estado dos diques, "?" com glossário, alerta de falha com detalhes e "Rodar de novo"; a grade virou "Modo técnico", só com cenários calculados | As classes usam só as cotas que o sistema tem (2,10 m e o pico de 2024); confirmar com a Defesa Civil | `cd dashboard && npm test`; abrir Validar previsões em 1280 e 390 px |
| 12 (`demo-fase12`) | Etapa 2: Visão geral abre com "O que precisa de você agora" (SOS sem responsável, avisos que vencem em 6 h, diques sem estado, previsões aguardando decisão); números em fonte normal em todas as telas; "provável", "limite baixo" e "limite alto" no lugar de P50, P05 e P95, com "?"; erros com o mesmo alerta | Nada | `cd dashboard && npm test`; percorrer o menu em 1280 e 390 px |
| 13 (`demo-fase13`) | Etapa 3: modo acessível no app (oferta no primeiro acesso, interruptor no topo, liga sozinho com fonte grande, negrito ou leitor de tela); cartão SEM RISCO / ATENÇÃO / SAIA AGORA, três botões grandes, "Ouvir" (expo-speech), tela cheia depois do SOS; "sem risco" só com resposta nova e lugar conhecido | Ouvir VoiceOver e TalkBack num aparelho de verdade (aqui só web, testes e montagem dos pacotes iOS e Android); rodar `npm install` em `frontend/` | `cd frontend && node --test "testes/*.test.ts"`; abrir o app e tocar em "Sim, ligar" |
| 14 (`demo-fase14`) | Etapa 4: 2.741 previsões refeitas de 2024 a 2026 com o que se sabia em cada dia (`src/retroativa.py`), em tabelas próprias; receita candidata com viés e faixa calibrados só com o passado; a tela Aprendizado separa "Em operação" de "Validação retroativa", com o gráfico das duas cheias. Resultado: **não promover** (ver "Resultados da etapa 4") | Com nível alto, repetir a leitura ainda ganha do modelo até 12 h | `cd backend/ML/v2 && .venv/bin/python -m pytest -q testes && .venv/bin/python src/retroativa.py validar`; abrir Aprendizado |
| 15 (`demo-fase15`) | Etapa 5: botão "Treinar modelo candidato" (só administração), em segundo plano, um por vez, com 5 etapas, tempo estimado, cancelamento e registro no Histórico; candidato ao lado do ativo com "Pode promover" ou "Não promova" e o motivo; promover e reverter separados, com confirmação e justificativa; sem dados, o botão diz o que falta; no servidor publicado fica desativado | O candidato treinado em 13/12 foi reprovado e fica só em paralelo, neste computador | `cd backend && .venv/bin/python -m pytest -q tests/test_aprendizado.py`; Aprendizado como `admin`, "Treinar modelo candidato" (cerca de 13 min) |

## Fase 9: robustez (uso repetido, abuso e bordas)

### Inventário das ações que gravam

| Ação (tela → API) | Proteção antes | Agora |
|---|---|---|
| SOS do app → `POST /publico/ocorrencias` | Só `chave_cliente`, nova a cada toque | Pedido ativo no app; toques no mesmo registro; agrupamento por aparelho; limite por IP e aparelho |
| Relato do app → mesma rota | `chave_cliente` | Limite (429, fica na fila do app); fora da região: 422 |
| Acompanhar pedido → `GET /publico/ocorrencias/{chave}` | Chave com `Math.random` | Sorteio criptográfico; qualquer chave do pedido; limite por IP |
| Mapa, abrigos, situação, avisos públicos (GET) | Nenhuma | 120 por minuto por IP, 429 com Retry-After |
| Aprovar, ajustar, rejeitar → `POST /previsoes/{id}/revisao` | UPDATE condicional + índice único | Igual (já seguro) + Idempotency-Key |
| Publicar mapa → `POST /publicacoes` | Mesma previsão: 409; índice único | Igual + Idempotency-Key |
| Retirar mapa → `POST /publicacoes/{id}/retirar` | Checagem fora do UPDATE (dois eventos) | UPDATE condicional |
| Rascunho de aviso → `POST /alertas` | Nenhuma (dois rascunhos) | Idempotency-Key |
| Publicar aviso → `POST /alertas/{id}/publicar` | UPDATE condicional | Igual + Idempotency-Key |
| Encerrar aviso → `POST /alertas/{id}/encerrar` | Checagem fora do UPDATE | UPDATE condicional |
| Ocupação → `POST /abrigos/{id}/ocupacao` | UPDATE atômico, mas repetir somava de novo | Idempotency-Key |
| Editar abrigo → `PUT /abrigos/{id}` | Última gravação vencia | If-Match (`atualizado_em`), 412 |
| Estoque → `POST /estoque/{id}/movimentos` | UPDATE atômico, mas repetir lançava de novo | Idempotency-Key |
| Voluntários, transportes, ocorrência da central, régua, diques (POST) | Nenhuma | Idempotency-Key |
| Mudar transporte, mudar ocorrência (PATCH) | Condicional (situação, versão) | Igual |
| Rodar o modelo → `POST /tarefas` | Trava única (409) | Igual |
| Entrar → `POST /sessao` | 5 falhas por minuto por usuário | + 30 falhas em 10 min por IP, Retry-After, memória limitada |
| Fila do app (segundo plano) | Repetia a cada 15 s sem variação | Espera crescente (5 s a 5 min) com variação; respeita 429 |
| Atualização automática do app | `setInterval` fixo; consultas iguais em paralelo | ±20% de variação; consulta igual em curso é reaproveitada |
| `pedir()` da dashboard | Nenhuma | Pedido igual em curso é reaproveitado; Idempotency-Key automática |

### Problemas corrigidos

| Problema | Onde estava | Como reproduzir | Correção | Teste |
|---|---|---|---|---|
| Cada toque no SOS criava um pedido | `frontend/src/app/socorro.tsx`, `operacoes_repositories.receber` | Tocar 10 vezes em Pedir socorro: 10 registros na central | Pedido ativo no app ("Ainda preciso de ajuda" soma toque, posição e horário); servidor agrupa por chave e por aparelho; tabela `ocorrencias_chaves` | `test_dez_toques_do_mesmo_aparelho_viram_um_pedido`, `test_ainda_preciso_de_ajuda_atualiza_o_mesmo_pedido`, `socorro.test.ts` |
| Sem limite nos endpoints públicos | `routes/operacoes.py`, `publico.py`, `situacao.py`, `alertas.py` | Repetir `GET /publico/abrigos` sem parar | `services/limite.py`: 429 com Retry-After; SOS acima do limite é gravado, marcado e recebe o recibo | `test_consultas_publicas_tem_limite`, `test_sos_acima_do_limite_e_gravado_e_marcado`, `test_relato_acima_do_limite_recebe_429_e_nao_grava` |
| Posição fora da região e relógio errado aceitos sem sinal | `schemas/operacoes.py` | SOS com lat/lon de São Paulo ou `criada_em` de 1970 | SOS entra com marca `fora_da_regiao` ou `relogio_do_aparelho`; relato e abrigo fora da região: 422 | `test_sos_fora_da_regiao_e_gravado_e_marcado`, `test_relogio_atrasado_do_aparelho_usa_a_hora_de_chegada`, `test_abrigo_fora_da_regiao_e_recusado` |
| Corpo de qualquer tamanho | `main.py` | POST com 300 KB | Middleware recusa acima de 256 KiB (413), mesmo sem Content-Length | `test_corpo_grande_demais_e_recusado` |
| Fila do app em rajada | `frontend/src/lib/pedidos.ts` | Ficar sem rede: tentativa a cada 15 s, todos juntos | Espera crescente com variação; 429 respeitado até no toque | `socorro.test.ts` |
| Envio repetido gravava de novo | Rotas de ocupação, estoque, cadastros, régua, diques, rascunho | Mesmo POST duas vezes (clique duplo, resposta perdida) | `services/idempotencia.py` + `dashboard/src/lib/idempotencia.ts` | `test_robustez_gravacoes.py`, `idempotencia.test.ts` |
| Duas pessoas no mesmo abrigo | `salvar_abrigo` | Dois PUT com a mesma versão | If-Match com `atualizado_em`, 412 | `test_duas_pessoas_editando_o_mesmo_abrigo` |
| Retirar mapa ou encerrar aviso duas vezes ao mesmo tempo | `publicacoes_repositories.retirar`, `alertas_repositories.encerrar` | Duas sessões leem antes de gravar: dois eventos | UPDATE condicional | `test_retirar_o_mapa_duas_vezes_ao_mesmo_tempo_grava_uma`, `test_encerrar_aviso_duas_vezes_ao_mesmo_tempo_grava_uma` |
| Listas com itens de qualquer tamanho | `AbrigoEntrada`, `VoluntarioEntrada`, `AlertaEntrada` | Recurso com 5000 caracteres | Até 80 (abrigo, voluntário) e 300 (orientação do aviso) | `test_listas_do_abrigo_tem_limite`, `test_habilidades_tem_limite`, `test_orientacao_do_aviso_tem_limite` |
| Login: trocar de usuário a cada tentativa nunca parava | `services/acesso.py` | 100 nomes diferentes do mesmo IP | Limite por IP, Retry-After, memória limitada | `test_robustez_login.py` |
| Consultas iguais em paralelo no app | `frontend/src/services/api.ts`, `use-atualizacao.ts` | Voltar ao app com o relógio vencendo | Consulta igual em curso reaproveitada; intervalo ±20% | `atualizacao.test.ts` |

### Teste no navegador (13/12/2026)

10 toques seguidos no Socorro do app (Chrome sem janela, posição de Pelotas): **um pedido só** em Ocorrências e SOS, com "10 toques · primeiro … · último …", e a fila mandou 5 envios em vez de 10. O `./start-local.sh` não pôde rodar como está neste computador: `backend/.venv` é um ambiente do Windows (o script criaria outro por cima) e a porta 5173 estava com o Vite de outra pessoa. Foram os mesmos passos (preparar_demo, uvicorn, dashboard e app) com `backend/.venv-wsl`, portas 8010/5181/8092 e um banco SQLite de rascunho.

### Pendente da fase 9

- Limite de requisições, chaves de idempotência e a trava do agrupamento ficam na memória do processo: com vários workers ou instâncias, cada um conta o seu. Em produção, levar para um armazenamento comum (tabela ou Redis).
- Atrás de proxy, ligar `CONFIAR_PROXY=1` para o limite usar o IP de `X-Forwarded-For`.
- Editar voluntário ainda vale a última gravação (sem If-Match).
- Dashboard: `useCarregar` ignora a resposta antiga ao trocar de tela, mas não cancela a requisição (sem AbortController).
- As telas com controle próprio de "ocupado" (Mapa público, Avisos, Diques, Régua, Simulações) ficaram como estavam: a proteção vem do `pedir()` e da Idempotency-Key.
- O app não manda `precisao_m` da posição.
- Migration `a1c9e4f27b60` conferida só pelo SQL gerado; não rodou em PostgreSQL nem no Neon.
- App testado só na web, não em aparelho.


## Melhorias finais (branch `feature/finais`, 13/12/2026)

### Falha das 22:50 de 12/12

- **Não foi o agendamento.** O workflow `mare-diario.yml` não tem nenhuma execução no GitHub até 09:05 de 13/12. A tentativa veio do `rodar_mare` rodado à mão contra o banco de produção, com o código que estava na dev entre 22:25 e 23:11 (commit `c3db06c`).
- **O que foi reproduzido.** Com esse mesmo código, a rodada passa quando o Python tem os pacotes do modelo e falha quando não tem (`No module named 'joblib'`). Nesse caso o banco guardava só "prever.py saiu com código 1", sem o motivo. É a causa mais provável, mas **não está confirmada**: a mensagem exata está só no banco de produção, que não foi acessado. Para confirmar: Histórico → Rodadas do modelo → linha das 22:50.
- **Correção.** O `rodar_mare` confere os pacotes antes de começar (etapa "ambiente", com o nome do pacote e o que fazer) e guarda a última linha de erro de qualquer saída inesperada.
- **A rodada das 22:46** entrou no formato antigo (4 prazos, só A e D, sem régua), porque o código daquela hora só importava isso. Agora uma saída assim é recusada. Uma rodada nova com `--telemetria`, feita aqui em um banco local, gravou 63 previsões (9 × 7), todas com a régua da Eclusa.
- **Em produção:** depois de publicar esta versão, rode o modelo de novo. A rodada nova passa a ser a mais recente e o aviso de falha some.

### Resultados da etapa 4

2.741 momentos de previsão refeitos (Porto, de 11/05 a 07/10/2024; Eclusa, de abr/2025 a dez/2026), um a cada 6 horas, com 8 prazos. Em cada um entra só o que existia na hora: régua até ali, ERA5 com 6 dias de atraso e previsão do GFS emitida pelo menos 6 h antes. O modelo foi treinado em 4 cortes no tempo, sempre antes do que prevê. Tudo vai para tabelas próprias (`previsao_retro`, origem `retroativa`), fora das contas da operação.

Erro médio em centímetros; entre parênteses, só com o nível em 1,80 m ou mais.

**Cheia de 2024, régua do Porto** (2024-05-11 a 2024-10-07)

| Prazo | Comparações (nível alto) | Ativo | Candidato | Repetir a leitura | Faixa: ativo, candidato |
|---|---|---|---|---|---|
| 1 h | 333 (183) | 0,8 (0,7) | 0,8 (0,7) | 0,7 (0,5) | 89%, 88% |
| 3 h | 325 (175) | 2,1 (2,1) | 2,0 (2,1) | 1,6 (1,4) | 84%, 83% |
| 6 h | 313 (164) | 2,8 (2,6) | 2,9 (2,6) | 2,9 (2,6) | 87%, 84% |
| 12 h | 299 (152) | 4,6 (4,3) | 4,9 (4,6) | 4,6 (4,6) | 89%, 89% |
| 24 h | 298 (155) | 6,3 (5,9) | 7,4 (7,6) | 7,1 (7,7) | 83%, 84% |
| 48 h | 287 (152) | 8,8 (8,6) | 10,1 (10,7) | 9,8 (12,1) | 80%, 81% |
| 72 h | 276 (148) | 9,8 (9,4) | 11,0 (11,2) | 11,4 (14,5) | 82%, 83% |
| 168 h | 244 (131) | 16,4 (17,0) | 17,9 (18,5) | 17,2 (21,5) | 81%, 82% |

**Cheia de 2026, régua da Eclusa** (2026-01-01 a 2026-12-11)

| Prazo | Comparações (nível alto) | Ativo | Candidato | Repetir a leitura | Faixa: ativo, candidato |
|---|---|---|---|---|---|
| 1 h | 1332 (143) | 1,3 (0,7) | 1,4 (0,6) | 1,6 (0,4) | 86%, 86% |
| 3 h | 1331 (143) | 3,5 (2,0) | 3,5 (1,5) | 3,8 (1,0) | 86%, 86% |
| 6 h | 1328 (146) | 5,8 (3,9) | 5,6 (2,8) | 6,1 (1,9) | 85%, 86% |
| 12 h | 1326 (146) | 7,2 (5,2) | 7,0 (5,1) | 8,0 (3,6) | 88%, 89% |
| 24 h | 1325 (146) | 8,3 (8,4) | 8,1 (8,7) | 9,5 (6,7) | 87%, 93% |
| 48 h | 1325 (146) | 9,6 (12,5) | 9,3 (12,8) | 11,9 (12,3) | 88%, 93% |
| 72 h | 1325 (146) | 10,2 (16,4) | 10,1 (15,8) | 13,1 (16,8) | 86%, 94% |
| 168 h | 1326 (146) | 13,5 (29,6) | 13,4 (27,2) | 16,4 (27,1) | 84%, 91% |

**Conclusão: não promover.** Na cheia de 2024 o candidato errou 11% mais que o ativo com nível alto; na de 2026 errou 10% menos que o ativo, mas 24% mais que repetir a leitura (média dos prazos). A receita não foi ajustada depois de ver esse resultado: isso usaria as cheias da prova para escolher o modelo.

O que mais importa para quem usa:

- No período todo, o modelo ativo erra menos que repetir a leitura em todos os prazos. **Com o nível alto, até 12 h, repetir a leitura da régua erra menos.** Em 24 h empata. O ganho aparece em 48 h e 72 h na cheia de 2024; na de 2026, só em 72 h, e pequeno.
- A faixa do ativo, que deveria conter 90% das medições, conteve de 86% a 88%. A do candidato fica entre 90% e 92% de 24 h a 72 h, e entre 85% e 88% até 12 h.
- A faixa de 7 dias é pouco útil em cheia: erro de 24 cm com nível alto.

Limites:

- "Ativo" aqui é a receita do modelo ativo treinada em cada corte, não o arquivo em uso, que já viu esses dados.
- Não há previsão do tempo arquivada antes de 2024. Por isso nenhuma previsão caiu no período de treino original (até mar/2022); a marca "dentro do treino" existe e é testada, mas está vazia.
- O desenho da rede foi escolhido em testes com dados até jun/2026: o resultado pode estar um pouco otimista.
- O Porto de 2024 tem buracos longos (defeito da régua) e o pico do início de maio ficou fora, porque a série horária dessa régua só começa em 10/05.
- Os pares da operação ainda são 2. Servem para a comparação lado a lado, que passa a valer no lugar da retroativa com 60 dias; não entram na calibração do candidato.

### Pendente das melhorias finais

- Ler no Histórico da produção a mensagem exata das 22:50, para confirmar a causa.
- Confirmar com a Defesa Civil as cotas usadas em Atenção, Alerta e Emergência.
- Ouvir o modo acessível com VoiceOver e TalkBack em aparelho.
- O teste de promover e reverter no navegador usou uma cópia do livro com um candidato aprovado fictício, porque o de verdade foi reprovado.
- O cancelamento vale para o servidor que começou o treino (uma instância, como na central local).
