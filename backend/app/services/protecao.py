"""Estado dos diques e bombas: guarda o que foi informado e avalia com a mesma regra do modelo."""

import importlib.util
from datetime import datetime, timezone
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.protecao import EstadoProtecao
from app.services.motor import PASTA_V2

# falha_informada: alguém viu e informou. O sistema nunca deduz uma falha.
ESTADOS = ("operando", "parcial", "excedida", "falha_informada", "desconhecido")


@lru_cache(1)
def _estado_v2():
    """ML/v2/src/estado.py só usa a biblioteca padrão: dá para carregar sem o ambiente do modelo."""
    spec = importlib.util.spec_from_file_location("mare_v2_estado", PASTA_V2 / "src" / "estado.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def ultimo_real(db: Session) -> EstadoProtecao | None:
    return db.scalars(
        select(EstadoProtecao).where(EstadoProtecao.simulado.is_(False))
        .order_by(EstadoProtecao.registrado_em.desc(), EstadoProtecao.id.desc()).limit(1)
    ).first()


def para_modelo(registro: EstadoProtecao | None) -> dict:
    """No formato de config/estado_protecao.json."""
    if registro is None:
        return {"diques": "desconhecido"}
    return {
        "diques": registro.diques,
        "bombas_fracao_disponivel": None if registro.bombas_fracao is None else float(registro.bombas_fracao),
        "fonte": f"{registro.fonte} (registro #{registro.id})",
        "registrado_em": registro.registrado_em.isoformat(),
        "validade_h": registro.validade_h,
    }


def vigente(db: Session, agora: datetime | None = None) -> dict:
    """O estado que vale agora, com os avisos de por que um registro foi ignorado."""
    registro = ultimo_real(db)
    return {**_estado_v2().avaliar(para_modelo(registro), agora or datetime.now(timezone.utc)),
            "registro_id": registro.id if registro else None}
