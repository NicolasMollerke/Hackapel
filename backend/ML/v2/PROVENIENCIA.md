# De onde vem cada dado

Coleta feita em 12/12/2026. Brutos em `dados_brutos/` (fora do git); tudo é refeito por `src/baixar_*.py`, `cenas.py`, `satelite.py` e `terreno.py`.

| Dado | Fonte | Período e frequência | Resolução, unidade, referência | Limitações |
|---|---|---|---|---|
| Nível, Eclusa do São Gonçalo (88690050) | ANA, telemetriaws1.ana.gov.br | 2020 a hoje, 15 min → hora | cm, zero da régua sem nivelamento conhecido | Falha grave de abr/2022 a 2023 (excluída); nada em 2024; dado bruto |
| Nível, Porto de Pelotas (88810100) | ANA | 10/05 a 07/10/2024 | cm; −0,17 m até o MDT (calibração v1) | Só 5 meses, com lacunas; começa depois do início da cheia |
| Nível, Laranjal (87955000) | ANA, HidroSerieHistorica | 09/1984 a 06/2026, 7h e 17h | cm; zero = −0,016 m (Imbituba, nota do SGB) | Lacuna de 11/05 a 09/2024; 4 valores removidos |
| Demais réguas da Lagoa, do Guaíba e de rios | ANA | variável | cm | Nem todas têm zero ortométrico |
| Clima observado | ERA5 (Copernicus) via Open-Meteo | 2019 a 2026, horário, 9 pontos | ~25 km, m/s, mm, hPa, UTC | Reanálise, não é estação; suaviza chuva forte |
| Previsão arquivada | GFS via Open-Meteo Previous Runs | 2024 a 2026, 1, 2, 3, 5 e 7 dias antes | ~13–25 km | Antes de 2024 não há arquivo: o treino usa o tempo observado |
| Clima diário longo | NASA POWER | 1981 a 2026 | ~50 km | Só diário |
| Água por satélite | Sentinel-2 L2A, Planetary Computer | 27 cenas com nível, 2018 a 2026 | 10 m, UTM 22S | Não vê água sob telhado, árvore ou nuvem; parte dos downloads falhou (HTTP 403) |
| Uso do solo | ESA WorldCover 2021 | 2021 | 10 m | — |
| Cursos d'água, aterros, serviços | OpenStreetMap | 12/2026 | vetor, WGS84 | Só 2 casas de bombas mapeadas; a cidade tem mais |
| Terreno | Kit da Prefeitura (MDT 2015) | 2015 | 50 cm → 2 e 10 m, UTM 22S | **Não registra obras após 2015, nem a elevação emergencial de 2024** |
| Domicílios | IBGE, CNEFE 2022 (kit) | 2022 | ponto | 165.896 domicílios particulares |
| Cadastro de alagados e mancha de 2024 | Prefeitura (kit) | 05/2024 | 10.680 domicílios; polígono | Mistura água do canal, chuva e critério administrativo |
| Mapa de inundação 2024 | UFPel / LGEA | 05/2024 | KML | Derivado de terreno e régua: não é observação pura |
| Cota de atenção 2,10 m; vazão das bombas | Prefeitura; imprensa | 2024 a 2026 | m; L/s | **Vazão das bombas sem confirmação do SANEP** |

## Cheias conferidas
Maiores picos diários no Laranjal (1984–2026): 05/2024 (2,88 m), 09/2023 (2,04), 10/2015 (2,02), 11/2023 (1,85), 10/2002 e 07/2025 (1,68). Na Eclusa, 31/08/2026 (2,56 m). **2004 não aparece** entre os maiores. 1984 quase não tem cobertura. Para 1941 só há um valor citado na imprensa (2,88 m), que não foi usado.

## O que é simulado
Cenários B a F, profundidades e manchas são **simulação**. Nenhuma linha simulada entra em treino ou teste como observação.
