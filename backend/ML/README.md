# ML · modelo do MARÉ

Modelo de enchente e tempo severo de Pelotas. Gera a previsão que vai primeiro para a Defesa Civil
(validar, ajustar ou rejeitar) e só depois para o app.

## O que tem aqui

| Arquivo | Para que serve |
| --- | --- |
| `modelo.py` | Ponto de entrada: `treinar()` e `prever()` |
| `pelotas_motor.py` | Motor da régua (mancha pelo MDT, com e sem dique), download da previsão (Open-Meteo) e redes de tempo severo |
| `comparar_colega.py` | Comparação com o modelo `pelotas-resiliente` e análise dos buracos do MDT (usado só no treino) |
| `ml_chuva/` | Código do modelo de chuva por blocos de 128 m (índice de saturação) |
| `modelo_treinado/` | Artefatos já treinados: limiares por pixel, domicílios, suscetibilidade, saturação, redes `.pt` e `relatorio.json` com as métricas |

## Prever (o que o backend usa)

```bash
pip install -r requirements.txt
```

```python
import modelo
modelo.prever(regua_atual=2.0)                       # baixa a previsão do tempo e grava saida/
modelo.prever(regua_atual=2.0, atualizar_previsao=False)  # usa a última previsão baixada em dados/real/
```

Saída em `saida/`: `painel.json` (horizontes 0–3 dias, alertas, enchente, saturação de chuva, validação),
`cenarios_resumo.csv`, `cenarios_por_bairro.csv`, `cenarios_mancha.geojson`, `alertas_7dias.csv` e
`suscetibilidade_blocos.geojson`. Cenários: "dique funcionando" e "sem dique".

`prever()` só precisa de `modelo_treinado/` e de internet (Open-Meteo, sem chave).

## Treinar de novo

`treinar()` precisa dos dados brutos, que não vão para o git por tamanho. Eles ficam na pasta `jupyter/`
do projeto; copie para cá mantendo os caminhos:

- `dados/mdt_50cm_2015_mosaico32bts.tif` (ou `dados/mdt_10m.tif`)
- `dados/residenciais_totais_Pelotas_IBGE_2022.xlsx`
- `dados/multirrisco/` (`alagadas.kmz`, `residencias.kml`, ...) e `dados/validacao/` (`cota2.kml`, `cota4.kml`)
- `dados/real/` (ERA5 e METAR SBPK; o motor baixa o que faltar)
- `saida/multirrisco/terreno.tif` e `saida/validacao/nivel_horario.csv`
- `ml_chuva/grade_mdt_128m.geojson` e os 3 CSVs de residências

Opcional: `modelo_colega/pelotas-resiliente/`. Sem ela, o treino usa o cache em `modelo_treinado/`.

## Métricas (relatorio.json)

AP em evento não visto: pico 25/05 0,552 → 0,775 e mapa de risco 07/05 0,839 → 0,867 (modelo antigo → atual).
Mancha da cheia de 2024: F1 0,79 / IoU 0,66. Tempo severo 2022–2025: AP trovoada 0,60 e rajada 0,50.
O MDT do colega foi escolhido olhando os mesmos dois eventos, então o ganho precisa ser confirmado numa próxima cheia.

## Para quem mantém o modelo

- `baixar_previsao()` em `pelotas_motor.py` grava `dados/real/previsao.json` sem criar a pasta antes.
  Como `dados/` fica fora do git, numa cópia nova do repositório (ou no GitHub Actions) a gravação falha,
  `prever()` registra "Previsão não atualizada" e quebra logo depois em `ler_previsao()` (FileNotFoundError).
  Sugestão: acrescentar `pasta.mkdir(parents=True, exist_ok=True)` no início de `baixar_previsao()`.
  Enquanto isso, `backend/scripts/rodar_mare.py` cria `dados/real/` e `ml_chuva/cache_chuva/` antes de chamar `prever()`.
