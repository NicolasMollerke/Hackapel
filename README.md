# PluVigia Pelotas (Hackapel)

Central da Defesa Civil e aplicativo da população para cheias no Canal São Gonçalo. O motor de
previsão é o MARÉ v2 (`backend/ML/v2`, experimental).

## Rodar a demonstração

```bash
./start-local.sh            # API em http://localhost:8000, dashboard em http://localhost:5173
./start-local.sh --parar    # encerra só o que o script iniciou
```

A central também roda o modelo: Inteligência → Aprendizado → Rodar o modelo (precisa do `backend/ML/v2/.venv` e de
internet). Fora da demonstração, duas coisas vêm desligadas e são ligadas no ambiente do servidor:
`RODAR_MODELO=1` (execuções pedidas pela central) e `RECEBER_OCORRENCIAS=1` (pedidos e relatos do app; só ligue com
alguém de plantão para atender).

Testes:

```bash
cd backend && .venv/bin/python -m pytest
cd backend/ML/v2 && .venv/bin/python -m pytest testes
cd dashboard && npm test && npm run build && npm run lint
cd frontend && node --test "testes/*.test.ts"
```

Usa um SQLite em `backend/dados_locais/` e a última rodada salva do v2, com a data real dela. Nunca lê
o `DATABASE_URL` do `backend/.env`. Usuários de teste (só nesse banco): `consulta`, `revisao`,
`publicacao` e `admin`, senha `demo`. Avisos e sons são simulados; nada sai do computador. Para
recomeçar do zero, pare os serviços e apague `backend/dados_locais/demo.sqlite3`.

O que cada fase entregou e como testar está em [PROGRESSO.md](PROGRESSO.md).

## Do dado à população

1. **Rodada**: 9 prazos (0 a 168 h) × 7 cenários (A a G). G é a faixa entre A e D: sem mediana e sem mapa.
2. **Revisão**: cada previsão é aprovada, ajustada ou rejeitada sozinha. O ajuste recalcula o impacto e cria
   uma previsão derivada; a original fica.
3. **Publicação**: decisão separada. O app só lê `GET /publico/mapa`, a previsão exata publicada e ainda válida.
4. **Aviso**: rascunho, prévia e confirmação. Sem previsão aprovada, é manual e exige justificativa.

## De onde vem o nível da régua

Cada régua (Porto, Eclusa, Laranjal) tem seu próprio zero. O sistema nunca compara nem substitui uma pela outra.

| Como roda | Régua usada |
|---|---|
| Workflow diário (08h23 em Brasília), sem régua | `--telemetria`: Eclusa, estação ANA 88690050 |
| Workflow manual com régua informada | Porto |
| `python -m scripts.rodar_mare` sem argumentos | última leitura válida do banco, com a referência dela |
| `--regua X --referencia eclusa` | a informada |

Só uma falha na **aquisição** do nível permite usar outra leitura, e só se ela tiver referência e no máximo
12 h. Falha de meteorologia, inferência, exportação ou importação encerra a tentativa, que fica registrada
com a etapa; a última rodada com sucesso continua valendo, identificada como anterior.

## Testes

```bash
cd backend && .venv/bin/python -m pytest -q
cd backend/ML/v2 && .venv/bin/python -m pytest -q testes
cd dashboard && npm run build && npm run lint
cd frontend && node --test "testes/*.test.ts"   # regras do app, sem instalar o Expo
```

Produção: PostgreSQL com PostGIS (`cd backend && alembic upgrade head`). `python -m scripts.limpar_banco` apaga
os detalhes de rodadas com mais de 30 dias em que ninguém decidiu nada.
