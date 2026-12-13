import os

from fastapi import FastAPI, Depends
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.routes.central import router as central_router
from app.routes.alertas import router as alertas_router
from app.routes.aprendizado import router as aprendizado_router
from app.routes.leituras import router as leituras_router
from app.routes.mare import router as mare_router
from app.routes.microrregioes import router as microrregioes_router
from app.routes.monitoramento import router as monitoramento_router
from app.routes.operacoes import publico as operacoes_publicas, router as operacoes_router
from app.routes.painel import router as painel_router
from app.routes.previsoes import router as previsoes_router
from app.routes.publico import router as publico_router
from app.routes.sessao import router as sessao_router
from app.routes.sistema import router as sistema_router
from app.routes.situacao import router as situacao_router
from app.services import motor

app = FastAPI()

# Origens locais (painel no Vite e app no Expo) + as de produção, separadas por vírgula em
# CORS_ORIGINS (ex.: CORS_ORIGINS=https://painel.exemplo.org).
ORIGENS_LOCAIS = ["http://localhost:5173", "http://localhost:8081"]
ORIGENS_PRODUCAO = [o.strip().rstrip("/") for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGENS_LOCAIS + [o for o in ORIGENS_PRODUCAO if o not in ORIGENS_LOCAIS],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/db-check")
def db_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"banco": "conectado"}


app.include_router(previsoes_router)
app.include_router(microrregioes_router)
app.include_router(alertas_router)
app.include_router(leituras_router)
app.include_router(situacao_router)
app.include_router(mare_router)
app.include_router(painel_router)
app.include_router(sessao_router)
app.include_router(central_router)
app.include_router(publico_router)
app.include_router(monitoramento_router)
app.include_router(operacoes_publicas)
app.include_router(operacoes_router)
app.include_router(sistema_router)
app.include_router(aprendizado_router)


@app.exception_handler(motor.MotorIndisponivel)
def _motor_indisponivel(_, erro):
    return JSONResponse(status_code=503, content={"detail": f"O motor MARÉ v2 não está disponível: {erro}"})


@app.exception_handler(motor.PedidoInvalido)
def _pedido_invalido(_, erro):
    return JSONResponse(status_code=422, content={"detail": str(erro)})

