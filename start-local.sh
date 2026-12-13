#!/usr/bin/env bash
# Sobe a demonstração local: API em :8000 e dashboard em :5173.
#
#   ./start-local.sh           prepara o banco, sobe os dois e abre a dashboard
#   ./start-local.sh --parar   encerra só o que este script iniciou
#   API_HOST=0.0.0.0 ./start-local.sh   deixa a API visível na rede local (app em um celular)
#
# Usa SEMPRE um SQLite local (backend/dados_locais/demo.sqlite3), mesmo que exista um
# backend/.env apontando para outro banco. Nada é enviado para fora: avisos são simulados.
set -euo pipefail
cd "$(dirname "$0")"
RAIZ="$PWD"
DADOS="$RAIZ/backend/dados_locais"
PY="$RAIZ/backend/.venv/bin/python"
mkdir -p "$DADOS"

parar() {
  for nome in api painel; do
    local arq="$DADOS/$nome.pid"
    [ -f "$arq" ] || continue
    local pid; pid="$(cat "$arq")"
    # O número pode ter sido reaproveitado por outro programa: confere antes de encerrar.
    if ps -p "$pid" -o command= 2>/dev/null | grep -qE 'uvicorn app.main:app|vite'; then
      kill "$pid" && echo "Encerrado: $nome ($pid)"
    fi
    rm -f "$arq"
  done
}

if [ "${1:-}" = "--parar" ]; then parar; exit 0; fi
parar

livre() { ! lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1; }
for porta in 8000 5173; do
  for _ in 1 2 3 4 5 6; do livre "$porta" && break; sleep 0.5; done
  if ! livre "$porta"; then
    echo "A porta $porta já está em uso por outro programa:" >&2
    lsof -nP -iTCP:"$porta" -sTCP:LISTEN >&2
    exit 1
  fi
done

if [ ! -x "$PY" ]; then
  echo "Criando backend/.venv…"
  python3 -m venv backend/.venv
fi
"$PY" -c 'import fastapi, geoalchemy2, shapely, uvicorn' 2>/dev/null \
  || "$PY" -m pip install -q -r backend/requirements.txt -r backend/requirements-dev.txt
[ -d dashboard/node_modules ] || (cd dashboard && npm ci)

export DATABASE_URL="sqlite:///$DADOS/demo.sqlite3"
export MODO_DEMO=1
export MARE_VERSAO_EXIBIDA="${MARE_VERSAO_LOCAL:-MARÉ v2}"

(cd backend && "$PY" -m scripts.preparar_demo)

(cd backend && exec nohup "$PY" -m uvicorn app.main:app --host "${API_HOST:-127.0.0.1}" --port 8000) >"$DADOS/api.log" 2>&1 &
echo $! >"$DADOS/api.pid"
(cd dashboard && VITE_API_URL=http://localhost:8000 exec nohup node_modules/.bin/vite --port 5173 --strictPort) >"$DADOS/painel.log" 2>&1 &
echo $! >"$DADOS/painel.pid"

espera() {
  for _ in $(seq 1 60); do curl -fs -o /dev/null "$1" && return 0; sleep 0.5; done
  echo "Não respondeu: $1. Veja $2" >&2
  tail -20 "$2" >&2
  exit 1
}
espera http://localhost:8000/health "$DADOS/api.log"
espera http://localhost:5173/ "$DADOS/painel.log"

cat <<FIM

Pronto.
  Dashboard  http://localhost:5173
  API        http://localhost:8000/docs
  Usuários   consulta, revisao, publicacao, admin (senha: demo)
  Parar      ./start-local.sh --parar
  Registros  backend/dados_locais/*.log
FIM
[ -n "${SEM_ABRIR:-}" ] || open http://localhost:5173 2>/dev/null || true
