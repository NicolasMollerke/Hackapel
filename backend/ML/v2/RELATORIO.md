# MARÉ v2: relatório

Todos os números saem de `resultados/metricas_modelos.csv`, `metricas/` e `comparacoes/`.

## Em resumo
- **Nível em 24 h:** nas mesmas 1.056 horas do teste do v1, o erro médio caiu de 7,10 para 6,22 cm. Repetir a leitura atual erra 7,37 cm.
- **Falsos alarmes no pico de 2024:** de 19.090 para 186 domicílios, no cenário de proteção operando. Em troca, os acertos caíram de 6.946 para 4.976.
- **Ponto fraco:** o modelo atrasa em subidas rápidas, e cerca de metade do cadastro de 2024 não é explicada pelo nível do canal.

## 1. Dados encontrados e baixados
Ver `PROVENIENCIA.md`. Destaques: 14.969 dias de nível no Laranjal (1984–2026); telemetria viva na Eclusa; previsões do tempo arquivadas desde 2024; 27 imagens Sentinel-2 com nível conhecido; mapa da UFPel.

## 2. Dados que faltam
- Série do Porto antes de 10/05/2024. As estações 88810000, 88790000, 88811000, 88900000 e 88700000 constam no inventário da ANA, mas o serviço não devolve dados.
- Cota de topo, estado e histórico dos diques; vazão e operação das bombas; rede de drenagem.
- Nível dentro das áreas protegidas, hora a hora.
- Rótulo por domicílio em qualquer evento além de maio de 2024.

## 3 e 4. Modelos treinados e tempo
| Módulo | Modelos | Tempo |
|---|---|---|
| A, nível horário | persistência, tendência, ridge e árvores com 6 grupos de variáveis | 86 s |
| A, redes | GRU, LSTM e TCN com quantis; 10 tentativas de Optuna (limite de tempo) | 28 min |
| A, teste final | misturas, intervalos conformais, 2 eventos | 18 min |
| A, lagoa diária 2005–2026 | árvores com validação ano a ano | 10 min |
| B, domicílios | árvores e logística, 7 grupos de variáveis | 76 s |
| B, redes | U-Net, Attention U-Net e ResUNet, 2 funções de perda, 5 dobras | 33 min |
| Operação | a mistura aprovada no teste, 3 redes GRU + árvores + ridge | 288 s |

**Não treinados:** TFT, ConvLSTM, U-Net com FiLM e simulação hidrodinâmica 2D. Há um só evento rotulado por domicílio, e as redes já perderam para modelos simples.

## 5. Antes e depois

**Nível, mesmas horas e mesma régua (Porto, ago–out/2024).** O v2 foi treinado só até mar/2022 e em outra régua.

| Horizonte | Repetir leitura | v1 | v2 |
|---|---|---|---|
| 6 h | 3,10 cm | **2,93** | 2,99 |
| 12 h | 5,00 | 4,81 | 4,80 |
| 24 h | 7,37 | 7,10 | **6,22** |

**Domicílios no pico de 2024 (cadastro: 10.680; 10.648 com altitude conhecida)**

| | Previstos | Corretos | Falsos alarmes | Não previstos | F1 |
|---|---|---|---|---|---|
| Simulador v1, sem dique | 26.036 | 6.946 | 19.090 | 3.702 | 0,38 |
| v1 com máscara "Dentro do Dique" | 4.924 | 4.845 | 79 | 5.803 | 0,62 |
| v2, cenário A (proteção operando) | 5.162 | 4.976 | 186 | 5.672 | 0,63 |
| v2, cenário B (proteção parcial) | 6.850 | 5.059 | 1.791 | 5.589 | 0,58 |
| v2, cenário C (contenção excedida) | 21.908 | 5.638 | 16.270 | 5.010 | 0,35 |
| v2, cenário D (falha) | 24.221 | 6.560 | 17.661 | 4.088 | 0,38 |
| v2, cenário E (bombas paradas, 30 mm de chuva) | 6.543 | 5.187 | 1.356 | 5.461 | 0,60 |

O cenário E usa a chuva do ERA5 nas 24 h até o pico do Porto. É uma simulação não validada: não indica que as bombas pararam em 2024.

Em área, contra o mapa da UFPel, o IoU foi de 0,72 (v1) para 0,84 (v2, A); contra o da Prefeitura, de 0,65 para 0,74. Contra o satélite, de 0,35 para 0,43.
**Ressalva:** a curva e os compartimentos foram definidos com o próprio evento de 2024, então esses valores de área são otimistas. Fora da dobra espacial, o F1 por domicílio do cenário A é 0,62: empate com a máscara do v1.

**Ablação, mesmos domicílios e mesmas dobras (AP)**

| Versão | AP |
|---|---|
| v1: só cota / cota + dique | 0,219 / 0,594 |
| 1. Relevo | 0,390 |
| 2. + diques e conectividade | 0,661 |
| 3. + drenagem e uso do solo | **0,684** |
| 4. + meteorologia | não avaliável: com um só evento, a chuva é igual para todas as casas |
| 5. Híbrido com redes | 0,654 |
| 6. Probabilístico, cenário A | 0,556 |

O ganho da versão 3 sobre o v1 é de +0,08 (intervalo de 90%: +0,03 a +0,18, reamostrando quarteirões). Mas o F1 dela (0,59) não supera o do v1 (0,62): ela ordena melhor, não decide melhor.

**Por que o simulador antigo superestimava.** 15.318 dos 19.090 falsos alarmes ficam atrás de uma única passagem do terreno a 2,64 m. O simulador enchia a área inteira assim que a água chegava a essa cota. Em 2024 isso não ocorreu: o satélite viu 0,9% dela alagada. O balanço de volume explica: pela largura da passagem entrariam no máximo cerca de 1,7 m³/s, e a área comporta 4,8 milhões de m³. Além disso, a marca "Dentro do Dique" não significa protegido: 13,6 km² com essa marca têm ligação direta com a água e alagaram quase por inteiro.

## 6. Gráficos e mapas
`comparacoes/figuras/` e `resultados/mapa_risco_interativo.html`.

## 7. Eventos que o modelo não viu
Erro médio (cm) com o canal em 1,8 m ou mais:

| | 6 h | 24 h | 48 h | 3 dias | 7 dias |
|---|---|---|---|---|---|
| Porto 2024: v2 / repetir leitura | 2,5 / 2,6 | 5,7 / 7,7 | 8,5 / 11,7 | 9,4 / 13,9 | 16,7 / 20,6 |
| Eclusa 2026: v2 / repetir leitura | 2,9 / 1,9 | 7,5 / 6,7 | 11,0 / 12,4 | 15,2 / 17,0 | 27,6 / 27,2 |

- **Até 3 h** não há ganho sobre repetir a leitura. **De 6 a 24 h** o ganho não se repetiu na cheia de 2026. **Em 48 h** houve ganho nos dois eventos. **3 dias** pede cautela: o intervalo de 90% cobriu 75%. **7 dias não é confiável em cheia**: cobriu 52%.
- **Subidas rápidas:** nas horas em que o canal subiu 20 cm ou mais em 24 h, o modelo ficou 21 a 24 cm abaixo do medido, e 81% a 85% dos valores passaram do limite alto.
- **Cota de 2,10 m com 24 h de antecedência:** o valor central avisou 15% a 25% das horas; o limite alto avisou 100%, com 87 a 148 horas de alarme falso. Por isso o painel destaca o limite alto.
- **Mancha em outro evento (satélite, treino sem 2024):** AP 0,60 em maio–julho de 2024. Somar chuva piorou (0,47).
- **Vento:** é o grupo de variáveis que mais ajuda sozinho. Em 24 h reduz o erro de 8,62 para 8,23 cm; com montante, chuva e previsão do tempo chega a 7,61.

## 8. Principais incertezas (efeito em domicílios, no pico de 2024)
| Fonte | Cenário A |
|---|---|
| Estado do dique, de operando a falha | até +18.646 |
| 150 mm de chuva, com bombas 100% / 0% (não validado) | +6.475 / +9.742 |
| Nível do canal ±15 cm | −651 a +811 |
| Altura do zero da régua ±9 cm | −405 a +464 |

O estado do dique pesa mais de 20 vezes o erro do nível. O Monte Carlo usa 4.000 sorteios; com isso, o ruído dos resultados fica abaixo de 0,4%.

## 9. Limites científicos
1. Não há probabilidade de falha de dique: faltam dados de engenharia. Cada cenário é condicional.
2. A curva de alagamento foi ajustada em um único evento. 5,7% das casas sem ligação com o nível também foram cadastradas.
3. 3.253 domicílios do cadastro estão acima da água de 2024: a causa provável é chuva, drenagem ou o contorno do polígono. O v2 não prevê isso.
4. O terreno é de 2015 e não tem as obras de 2024.
5. A referência vertical da Eclusa é uma aproximação de ±15 cm.
6. O cenário D iguala a água dentro e fora, sem tempo de enchimento: é um limite alto.
7. Chuva acumulada (E e F) não foi validada e tende a exagerar.

## 10. Versão recomendada
- **Nível:** a mistura escolhida na validação e aprovada no teste: ridge + árvores até 3 h, árvores + GRU de 6 h a 3 dias, as três em 7 dias. Uma versão mais leve, sem GRU, foi testada e **descartada**: em 24 h errou mais que repetir a leitura atual nos dois eventos (7,5 contra 7,0 cm e 6,4 contra 5,9 cm). Está em `experimentos/descartados`.
- **Mancha:** física calibrada por cenário (6). Tem AP menor que a versão 3, mas responde ao nível e ao estado do dique, e as árvores só reproduzem 2024.
- **Uso:** apoio interno, ao lado do v1. Não serve para alerta público sem revisão da Defesa Civil.

## 11. O que pedir
**Defesa Civil:** cota e estado de cada trecho de dique, com data; horários de falha, extravasamento e reforço em 2024 e 2026; registro de ruas alagadas por evento; validação dos mapas.
**SANEP:** vazão, cota de acionamento e histórico das casas de bombas; níveis internos; cadastro da drenagem; chuva dos pluviômetros próprios.
**ANA, SGB e Agência da Lagoa Mirim:** séries antigas do Porto, zero ortométrico da Eclusa e do Porto, correção da falha de 2022–2023.

## 12. Rodar de novo
Ver `README.md`.
