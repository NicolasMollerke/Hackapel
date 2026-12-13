"""Prepara o banco de DEMONSTRAÇÃO local (SQLite) com a última rodada salva do MARÉ v2.

Uso (o ./start-local.sh chama): DATABASE_URL=sqlite:///dados_locais/demo.sqlite3 python -m scripts.preparar_demo
Pode rodar de novo: não apaga nada e só importa a rodada salva se ela ainda não estiver no banco.
Recusa qualquer banco que não seja SQLite: os usuários de teste nunca entram na produção.
"""

import json
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.database import Base, SessionLocal, engine
from app.config.sqlite_geo import criar_esquema
from app.models.agente import Agente, Perfil
from app.models.execucao import ExecucaoModelo, StatusExecucao
from app.services.acesso import AGENTES_DEMO, gerar_hash
from scripts import demo_operacoes, importar_motor
from scripts.seed_microrregioes import semear_sqlite

SAIDA_V2 = Path(__file__).resolve().parents[1] / "ML" / "v2" / "resultados" / "app"


def criar_agentes(db: Session) -> int:
    existentes = set(db.scalars(select(Agente.usuario)))
    novos = [Agente(usuario=a["usuario"], nome=a["nome"], perfil=Perfil(a["perfil"]), senha_hash=gerar_hash(a["senha"]))
             for a in AGENTES_DEMO if a["usuario"] not in existentes]
    db.add_all(novos)
    return len(novos)


def rodada_ja_importada(db: Session, gerado_em: str) -> bool:
    return any((r or {}).get("emitida_em") == gerado_em for r in db.scalars(
        select(ExecucaoModelo.resumo).where(ExecucaoModelo.status == StatusExecucao.sucesso)))


def main() -> int:
    if engine.dialect.name != "sqlite":
        sys.exit("Este script só prepara o banco local de demonstração (DATABASE_URL=sqlite:///...).")
    novas = criar_esquema(engine, Base)
    if novas:
        print("Colunas acrescentadas:", ", ".join(novas))
    with SessionLocal() as db:
        print(f"Microrregiões novas: {semear_sqlite(db)}; agentes de teste novos: {criar_agentes(db)}")
        db.commit()
        if demo_operacoes.criar(db):
            print("Abrigos, estoque, voluntários e ocorrências FICTÍCIOS criados.")
        gerado_em = json.loads((SAIDA_V2 / "previsoes_v2.json").read_text(encoding="utf-8"))["gerado_em"]
        importar = not rodada_ja_importada(db, gerado_em)
    if importar:
        # iniciada_em = hora real da rodada salva, não a de agora.
        importar_motor.importar(SAIDA_V2, iniciada_em=datetime.fromisoformat(gerado_em))
    print(f"Rodada salva do MARÉ v2, emitida em {gerado_em}: {'importada agora' if importar else 'já estava no banco'}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
