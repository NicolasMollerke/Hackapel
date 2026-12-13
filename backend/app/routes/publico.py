"""O que o app da população lê sem entrar."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.models.execucao import ExecucaoModelo
from app.models.previsao import CENARIOS
from app.repositories import previsoes_repositories, publicacoes_repositories
from app.schemas.publico import MapaPublico
from app.services import limite

router = APIRouter(prefix="/publico", tags=["público"], dependencies=[Depends(limite.consulta_publica)])


@router.get("/mapa", response_model=MapaPublico)
def mapa(db: Session = Depends(get_db)):
    """O mapa publicado agora, com a geometria na mesma resposta. Sem publicação: `sem_publicacao` e o motivo."""
    agora = datetime.now(timezone.utc)
    p = publicacoes_repositories.vigente(db)
    if p is None:
        ultima = publicacoes_repositories.ultima(db)
        motivo = "nenhuma" if ultima is None else "retirada" if ultima.estado == "retirada" else "expirada"
        return {"estado": "sem_publicacao", "motivo": motivo, "consultado_em": agora}
    v = p.previsao
    execucao = db.get(ExecucaoModelo, v.execucao_id) if v.execucao_id else None
    return {
        "estado": "vigente",
        "consultado_em": agora,
        "publicacao": {
            "id": p.id, "previsao_id": v.id, "versao_modelo": execucao.versao_modelo if execucao else None,
            "cenario": v.cenario, "nome_cenario": CENARIOS.get(v.cenario, v.cenario),
            "horizonte_horas": v.horizonte_horas, "emitida_em": v.emitida_em, "alvo_em": v.alvo_em,
            "referencia": v.referencia, "nivel_m": v.nivel_canal_m, "nivel_min_m": v.nivel_min_m,
            "nivel_max_m": v.nivel_max_m, "domicilios": v.domicilios_atingidos,
            "publicada_em": p.publicada_em, "valida_ate": p.valida_ate,
        },
        "areas": previsoes_repositories.areas_geojson(db, v.id),
    }
