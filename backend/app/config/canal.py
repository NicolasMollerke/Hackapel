import logging
import os
from decimal import Decimal, InvalidOperation

logger = logging.getLogger(__name__)


def cota_atencao_canal_m() -> Decimal | None:
    """Cota de atenção do Canal São Gonçalo, lida de COTA_ATENCAO_CANAL_M no .env.

    Opcional: sem a variável (ou com valor inválido) devolve None e o app esconde a linha.
    O valor não tem padrão de propósito: precisa vir de fonte oficial.
    """
    valor = os.getenv("COTA_ATENCAO_CANAL_M", "").strip()
    if not valor:
        return None
    try:
        return Decimal(valor.replace(",", "."))
    except InvalidOperation:
        logger.warning("COTA_ATENCAO_CANAL_M inválida: %r (ignorada)", valor)
        return None
