# MARÉ v2: previsão de enchente (experimental)

Nível do Canal São Gonçalo de 1 h a 7 dias, área alagável por cenário de dique e domicílios por microrregião, com incerteza.
**Não é alerta oficial.** O modelo v1 (`../modelo.py`) não foi alterado.

## Rodar

```bash
cd backend/ML/v2
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python src/prever.py          # telemetria ao vivo; ~1 min; grava resultados/
.venv/bin/python src/mapa.py            # resultados/mapa_risco_interativo.html
.venv/bin/python src/exportar_app.py    # resultados/app/, formato do importar_motor
.venv/bin/python -m pytest -q testes
```

Leitura informada à mão: `python src/prever.py --nivel 2.35 --regua porto --fonte "Defesa Civil"`.
Réguas aceitas: `eclusa`, `porto`, `laranjal`. Cada uma tem seu zero: não troque uma pela outra.

Estado dos diques e bombas: editar `config/estado_protecao.json` com fonte e horário (com fuso). Sem isso, ou vencido, vale "desconhecido".

Levar ao banco (o backend já roda o v2 por padrão): `cd backend && python -m scripts.rodar_mare --regua 2.35 --referencia porto` (use `--dry-run` antes). Só importar uma saída já gerada: `python -m scripts.importar_motor --saida ML/v2/resultados/app`.

## Aprendizado contínuo

```bash
.venv/bin/python src/aprender.py diario      # guarda observação e previsão; agendar 1x por dia
.venv/bin/python src/aprender.py status
.venv/bin/python src/aprender.py candidato   # retreina e deixa em sombra
.venv/bin/python src/retroativa.py validar     # o que o modelo teria previsto de 2024 a 2026 (resultados/retroativa.json)
.venv/bin/python src/dados_treino.py           # diz o que falta para treinar, ou nada
.venv/bin/python src/aprender.py promover --por NOME --motivo TEXTO   # só se a validação retroativa (ou 60 dias de operação) aprovar
.venv/bin/python src/aprender.py reverter --por NOME --motivo TEXTO
```

Previsões, observações e decisões não podem ser alteradas nem apagadas no banco. Nenhuma troca é automática.

## Refazer tudo do zero

Precisa dos dados do kit em `MARE_DADOS` (padrão: `jupyter/dados`). Ordem:

```
baixar_ana · baixar_meteo · cenas · satelite 230 60          # horas, depende da rede
modulo_c · terreno · zonas · empacotar                       # ~10 min
modulo_a (1,5 min) · modulo_a_lagoa (10) · modulo_a_redes cpu 1500 (28) · modulo_a_final (18)
modulo_b (2) · modulo_b_redes (35) · modulo_b_eventos (2) · modulo_c_balanco
treinar_producao (5) · horizontes · comparar_v1_nivel · subidas · avaliar_cenarios · relatorio
```

Tempos medidos em Apple M2, 16 GB. O notebook `notebooks/mare_enchentes_v2.ipynb` executa a parte leve e tem `REFAZER = True` para o resto.

Resultados e limites: `RELATORIO.md`. Origem dos dados: `PROVENIENCIA.md`.
