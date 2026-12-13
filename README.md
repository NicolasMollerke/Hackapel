# PluVigia Pelotas

Sistema de alerta de cheias do Canal São Gonçalo para Pelotas/RS, desenvolvido no **Hackapel**.

Ele liga três partes:

- o **motor de previsão MARÉ v2**, que estima o nível do canal de 1 hora a 7 dias e as áreas que podem alagar;
- a **Central da Defesa Civil** (painel web), onde os agentes revisam as previsões e decidem o que publicar;
- o **aplicativo PluVigia** (Android), que mostra à população o mapa publicado, os avisos oficiais, os abrigos e um botão de socorro.

> **Aviso:** o MARÉ v2 é experimental. Nenhuma previsão chega à população sem a revisão e a
> publicação de um agente da Defesa Civil. Os cenários de dique, as profundidades e as manchas
> são simulações.

---

## Sumário

- [Do dado à população](#do-dado-à-população)
- [Arquitetura](#arquitetura)
- [Funcionalidades](#funcionalidades)
- [O modelo MARÉ v2](#o-modelo-maré-v2)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Como rodar](#como-rodar)
- [Variáveis de ambiente](#variáveis-de-ambiente)
- [Testes](#testes)
- [Publicação (deploy)](#publicação-deploy)
- [Fluxo de trabalho no Git](#fluxo-de-trabalho-no-git)
- [Fontes de dados](#fontes-de-dados)
- [Limitações conhecidas](#limitações-conhecidas)

---

## Do dado à população

1. **Rodada do modelo.** Todo dia às 08h23 (horário de Brasília), o GitHub Actions roda o MARÉ v2. O nível vem
   da telemetria da ANA, e o modelo gera 9 prazos (de 0 a 168 h) × 7 cenários de proteção (A a G).
2. **Revisão.** Na Central, um agente aprova, ajusta ou rejeita cada previsão separadamente. O ajuste
   recalcula o impacto e cria uma previsão derivada; a original é mantida.
3. **Publicação.** Publicar é uma decisão à parte, com prazo de validade. O app só lê o mapa publicado
   e ainda válido (`GET /publico/mapa`).
4. **Aviso.** Os avisos à população passam por rascunho, prévia e confirmação. Sem previsão aprovada, o aviso
   é manual e exige justificativa.
5. **Resposta.** Pedidos de socorro e relatos do app chegam à Central, que faz a triagem, define um
   responsável e acompanha os abrigos.

## Arquitetura

```mermaid
flowchart LR
    ANA[Telemetria ANA<br/>régua da Eclusa] --> MARE
    OM[Open-Meteo<br/>ERA5 e GFS] --> MARE
    MARE[Motor MARÉ v2<br/>backend/ML/v2] -->|rodada diária<br/>GitHub Actions| DB[(PostgreSQL + PostGIS<br/>Neon)]
    DB <--> API[API FastAPI<br/>backend/]
    API <--> CENTRAL[Central da Defesa Civil<br/>dashboard/ · React + Vite]
    API <--> APP[App PluVigia<br/>frontend/ · Expo]
```

| Parte | Tecnologias | Pasta |
|---|---|---|
| API | Python 3.13, FastAPI, SQLAlchemy 2, GeoAlchemy2, Alembic | `backend/` |
| Banco | PostgreSQL com PostGIS (Neon) em produção; SQLite na demonstração local | — |
| Motor de previsão | Python 3.12, scikit-learn, PyTorch, GeoPandas, Rasterio | `backend/ML/v2/` |
| Central | React, Vite, TypeScript, Tailwind CSS, MapLibre GL | `dashboard/` |
| App | Expo (SDK 58), React Native, Expo Router, NativeWind, react-native-maps | `frontend/` |
| Automação | GitHub Actions (CI e rodada diária do modelo) | `.github/workflows/` |

## Funcionalidades

### Central da Defesa Civil (`dashboard/`)

Acesso com usuário e senha, em quatro perfis: consulta, revisão, publicação e administração.

| Grupo | Telas |
|---|---|
| Monitoramento | Visão geral ("o que precisa de você agora"), mapa de risco, régua do canal, diques e bombas, tempo severo |
| Operações | Validar previsões, mapa público, avisos publicados, ocorrências e SOS, abrigos |
| Inteligência | Simulações (comparar cenários), aprendizado (modelo ativo × candidato) |
| Sistema | Histórico, agentes, configurações |

### Aplicativo PluVigia (`frontend/`)

- **Mapa:** áreas de risco publicadas pela Defesa Civil, com a localização do usuário.
- **Alertas:** avisos oficiais em vigor e a situação da região onde a pessoa está.
- **Socorro:** pedido de ajuda com a localização. Ele funciona sem rede (fila com reenvio) e não duplica o pedido se a pessoa tocar várias vezes.
- **Relatos:** ocorrências enviadas pela população.
- **Modo acessível:** letras grandes, três botões principais e leitura em voz alta.

## O modelo MARÉ v2

O motor fica em `backend/ML/v2` e tem documentação própria:

- [README do MARÉ v2](backend/ML/v2/README.md): como rodar, aprendizado contínuo e como refazer tudo do zero;
- [RELATORIO.md](backend/ML/v2/RELATORIO.md): resultados, comparações e limites;
- [PROVENIENCIA.md](backend/ML/v2/PROVENIENCIA.md): de onde vem cada dado.

O que ele faz:

- **Nível do canal:** previsão de 1 hora a 7 dias, com uma faixa (limite baixo, provável e limite alto). Combina modelos lineares, árvores e redes GRU.
- **Área alagável:** calculada para cada cenário de proteção (A: proteção operando … D: falha; E e F: chuva com bombas paradas; G: faixa entre A e D).
- **Impacto:** domicílios atingidos por microrregião.

Os principais resultados, com os números do relatório:

- **Erro em 24 h:** o erro médio do nível caiu de 7,10 cm (v1) para 6,22 cm nas mesmas horas de teste. Repetir a última leitura erra 7,37 cm.
- **Falsos alarmes:** no pico de 2024, com a proteção operando, os domicílios marcados por engano caíram de 19.090 para 186. Em troca, os acertos caíram de 6.946 para 4.976.
- **Ponto fraco:** em subidas rápidas, e com o nível alto até 12 h, repetir a leitura da régua ainda erra menos que o modelo.

### De onde vem o nível da régua

Cada régua (Porto, Eclusa, Laranjal) tem seu próprio zero. O sistema nunca compara nem troca uma pela outra.

| Como roda | Régua usada |
|---|---|
| Workflow diário (08h23), sem régua informada | `--telemetria`: Eclusa, estação ANA 88690050 |
| Workflow manual, com régua informada | Porto |
| `python -m scripts.rodar_mare` sem argumentos | Última leitura válida do banco, com a referência dela |
| `--regua X --referencia eclusa` | A informada |

Só uma falha na **aquisição** do nível permite usar outra leitura, e só se ela tiver referência e no máximo
12 horas. Falhas de meteorologia, inferência, exportação ou importação encerram a tentativa, que fica registrada
com a etapa em que parou. Nesse caso, a última rodada com sucesso continua valendo, identificada como anterior.

## Estrutura do repositório

```
.
├── backend/              API FastAPI
│   ├── app/              rotas, modelos, schemas, repositórios e serviços
│   ├── migrations/       migrations do Alembic (PostgreSQL/PostGIS)
│   ├── scripts/          rodar_mare, importar_motor, preparar_demo, seeds, limpar_banco
│   ├── seed/             microrregiões e camadas de Pelotas (GeoJSON/KML)
│   ├── tests/            testes da API (pytest)
│   └── ML/
│       ├── v2/           motor MARÉ v2 (código, modelos, resultados e relatórios)
│       └── modelo.py     MARÉ v1 (referência; usado pelo v2 para tempo severo e bairros)
├── dashboard/            Central da Defesa Civil (React + Vite)
├── frontend/             app PluVigia (Expo / React Native)
├── docs/                 protótipos de tela (design) e capturas
├── assets/               logo do projeto
├── .github/workflows/    ci.yml e mare-diario.yml
├── start-local.sh        sobe a demonstração local
└── PROGRESSO.md          o que cada fase entregou, pendências e como testar
```

## Como rodar

### Demonstração local (Linux, macOS ou WSL)

```bash
./start-local.sh            # API em http://localhost:8000 e Central em http://localhost:5173
./start-local.sh --parar    # encerra só o que o script iniciou
API_HOST=0.0.0.0 ./start-local.sh   # deixa a API visível na rede (para o app num celular)
```

- **Banco:** usa sempre um SQLite em `backend/dados_locais/`, com a última rodada salva do MARÉ v2. Ele **nunca** lê o `DATABASE_URL` do `backend/.env`.
- **Usuários de teste** (só nesse banco): `consulta`, `revisao`, `publicacao` e `admin`, todos com a senha `demo`.
- **Envios:** avisos e sons são simulados; nada sai do computador.
- **Recomeçar do zero:** pare os serviços e apague `backend/dados_locais/demo.sqlite3`.

### Desenvolvimento no Windows (Git Bash)

O `start-local.sh` espera um ambiente Unix. No Windows, suba cada parte num terminal.

**API** (contra o banco do `backend/.env`):

```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0
```

**Central:**

```bash
cd dashboard
npm install
npm run dev                 # http://localhost:5173 (VITE_API_URL no dashboard/.env)
```

**App:**

```bash
cd frontend
npm install
npx expo start -c           # abra no Expo Go; EXPO_PUBLIC_API_URL no frontend/.env
```

No celular, use o IP do computador na rede (`http://192.168.x.x:8000`), nunca `localhost`.

### Rodar o modelo

O motor tem um ambiente Python próprio, em `backend/ML/v2/.venv` (Python 3.12):

```bash
cd backend/ML/v2
py -3.12 -m venv .venv                      # no Linux/macOS: python3.12 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt

cd ../..                                     # volta para backend/
python -m scripts.rodar_mare --telemetria    # nível da ANA; ou --regua 2.35 [--referencia eclusa]
python -m scripts.rodar_mare --regua 3.0 --dry-run   # roda sem gravar no banco
```

Fora da demonstração, duas funções vêm desligadas e são ligadas no ambiente do servidor:

- `RODAR_MODELO=1`: permite rodar o modelo pela Central;
- `RECEBER_OCORRENCIAS=1`: recebe pedidos e relatos do app. Só ligue com alguém de plantão para atender.

## Variáveis de ambiente

| Variável | Onde | Para que serve |
|---|---|---|
| `DATABASE_URL` | `backend/.env`, Render e GitHub Secrets | Conexão com o PostgreSQL (Neon). **Nunca vai para o git.** |
| `CORS_ORIGINS` | API | Endereços da Central em produção, separados por vírgula |
| `CONFIAR_PROXY` | API | `1` atrás de proxy (Render), para o limite de requisições usar o IP real |
| `RODAR_MODELO` | API | `1` permite rodar o modelo pela Central |
| `RECEBER_OCORRENCIAS` | API | `1` recebe SOS e relatos do app |
| `MARE_VERSAO_EXIBIDA` | API | Versão do modelo mostrada no app e na Central (padrão: `MARÉ v2`) |
| `COTA_ATENCAO_CANAL_M` | API | Cota de atenção do canal (padrão do sistema: 2,10 m) |
| `MODO_DEMO` | API | `1` só na demonstração local (mostra os usuários de teste) |
| `VITE_API_URL` | `dashboard/.env` e Vercel | Endereço da API usado pela Central |
| `EXPO_PUBLIC_API_URL` | `frontend/.env` e `eas.json` | Endereço da API usado pelo app |

## Testes

```bash
cd backend && python -m pytest -q
cd backend/ML/v2 && .venv/bin/python -m pytest -q testes
cd dashboard && npm test && npm run build && npm run lint
cd frontend && node --test "testes/*.test.ts"     # regras do app, sem instalar o Expo
```

O CI (`.github/workflows/ci.yml`) roda os testes do backend, da Central e do app a cada pull request.

## Publicação (deploy)

Tudo usa planos gratuitos.

| Parte | Serviço | Configuração |
|---|---|---|
| Banco | **Neon** (PostgreSQL + PostGIS) | Rodar `alembic upgrade head` a cada migration nova |
| API | **Render** (Web Service) | Root Directory `backend`; Build `pip install -r requirements.txt`; Start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`; Health Check `/health`; variáveis `DATABASE_URL`, `PYTHON_VERSION`, `CORS_ORIGINS`, `CONFIAR_PROXY=1` |
| Central | **Vercel** | Root Directory `dashboard`, preset Vite, variável `VITE_API_URL` |
| Rodada diária | **GitHub Actions** (`mare-diario.yml`) | Secret `DATABASE_URL`; roda às 08h23 ou manualmente (Run workflow) |
| App Android | **EAS Build** (Expo) | `eas build -p android --profile preview` gera o APK |

**Observações**

- **Render grátis:** o serviço "dorme" depois de 15 minutos sem uso e leva cerca de 1 minuto para acordar. Antes de uma apresentação, abra `/health`.
- **Primeiro administrador:** veja [Acesso à Central publicada](#acesso-à-central-publicada).
- **Google Maps no APK:** no Android, o mapa do app usa o Google Maps. A chave vai em `plugins.react-native-maps.androidGoogleMapsApiKey`, no `frontend/app.json`, restrita ao **Maps SDK for Android** e ao pacote `br.ufpel.pluvigia`.

### Acesso à Central publicada

Na Central publicada na Vercel, que usa o banco do Neon, **os usuários de teste não existem**. Os usuários `admin`,
`consulta`, `revisao` e `publicacao`, com a senha `demo`, só funcionam na demonstração local (`./start-local.sh`).

- **Login:** o usuário administrador de produção é `nicolas`. A senha foi definida por quem criou o usuário e **não
  fica registrada em nenhum arquivo**: peça a ele.
- **Novos agentes:** com o administrador, crie os logins da equipe em **Sistema → Agentes**, com o perfil de cada
  um (consulta, revisão, publicação ou administração).

**Criar o primeiro administrador.** Só um administrador pode criar agentes pela Central, então o primeiro é
criado direto no banco. No Git Bash, na pasta `backend`, com o `.venv` ativo e o `DATABASE_URL` do Neon no
`backend/.env`:

```bash
alembic upgrade head
python -c "
from getpass import getpass
from app.config.database import SessionLocal
from app.models.agente import Agente, Perfil
from app.services.acesso import gerar_hash
with SessionLocal() as db:
    db.add(Agente(usuario='nicolas', nome='Nicolas Mollerke', perfil=Perfil.administracao, senha_hash=gerar_hash(getpass('Senha: '))))
    db.commit()
print('Administrador criado')"
```

**Trocar a senha de um agente:**

```bash
python -c "
from getpass import getpass
from sqlalchemy import select
from app.config.database import SessionLocal
from app.models.agente import Agente
from app.services.acesso import gerar_hash
with SessionLocal() as db:
    a = db.scalars(select(Agente).where(Agente.usuario == 'nicolas')).one()
    a.senha_hash = gerar_hash(getpass('Nova senha: '))
    db.commit()
print('Senha trocada')"
```

Nos dois comandos, a senha é digitada quando o terminal pede e **não aparece na tela**. Se o Git Bash travar
nesse ponto, rode de novo com `winpty` antes do `python`. Nunca coloque senhas no README nem em outro arquivo
do repositório.

## Fluxo de trabalho no Git

- **`main`:** versão publicada.
- **`dev`:** integração.
- **`feature/<nome>`:** uma branch por tarefa, criada a partir da `dev` atualizada e mesclada por pull request.

```bash
git checkout dev && git pull origin dev
git checkout -b feature/minha-tarefa
# ... commits ...
git push -u origin feature/minha-tarefa     # depois, abra o PR para a dev
```

Nunca faça commit de arquivos `.env`: o `backend/.env` tem a senha do banco.

## Fontes de dados

| Dado | Fonte |
|---|---|
| Nível do canal (Eclusa, Porto, Laranjal) | ANA (telemetria e HidroSerieHistorica) |
| Clima observado e previsão do tempo | ERA5 (Copernicus) e GFS, via Open-Meteo |
| Terreno (MDT 2015), domicílios (CNEFE 2022), cadastro e mancha de 2024 | Prefeitura de Pelotas e IBGE |
| Mapa de inundação de 2024 | UFPel / LGEA |
| Água por satélite | Sentinel-2 (Microsoft Planetary Computer) |
| Uso do solo, cursos d'água | ESA WorldCover, OpenStreetMap |

Detalhes, períodos e limitações de cada fonte: [PROVENIENCIA.md](backend/ML/v2/PROVENIENCIA.md).

Dados meteorológicos: [Open-Meteo.com](https://open-meteo.com) (CC BY 4.0).

## Limitações conhecidas

- **Sem probabilidade de falha de dique:** cada cenário é condicional, porque faltam dados de engenharia.
- **Calibração com um só evento:** a curva de alagamento foi calibrada no evento de maio de 2024.
- **Cotas de alerta:** as cotas de Atenção, Alerta e Emergência ainda precisam ser confirmadas com a Defesa Civil.
- **App:** ainda não foi testado em aparelho com leitor de tela (TalkBack/VoiceOver), e o APK gerado pelo EAS ainda está em correção. Para a demonstração, use o Expo Go.

O andamento de cada fase, as pendências e como testar estão em [PROGRESSO.md](PROGRESSO.md).
