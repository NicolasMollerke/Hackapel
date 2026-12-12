from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.routes.alertas import router as alertas_router
from app.routes.leituras import router as leituras_router
from app.routes.mare import router as mare_router
from app.routes.microrregioes import router as microrregioes_router
from app.routes.previsoes import router as previsoes_router
from app.routes.situacao import router as situacao_router

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:8081"],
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
