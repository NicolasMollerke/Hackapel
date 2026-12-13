"""Ajustes da central que um administrador pode mudar. Cota, modelo e versão exibida não ficam aqui:
vêm do MARÉ v2 e do ambiente do servidor."""

from sqlalchemy.orm import Session

from app.models.operacoes import Configuracao

OPCOES = {
    "atualizacao_s": {"padrao": 60, "minimo": 15, "maximo": 900, "unidade": "segundos",
                      "rotulo": "De quanto em quanto tempo o painel busca novidades"},
    "rodada_antiga_h": {"padrao": 24, "minimo": 1, "maximo": 168, "unidade": "horas",
                        "rotulo": "A partir de que idade a rodada é avisada como antiga"},
    "abrigo_desatualizado_h": {"padrao": 12, "minimo": 1, "maximo": 168, "unidade": "horas",
                               "rotulo": "A partir de quando os dados de um abrigo são avisados como antigos"},
}


def todas(db: Session) -> list[dict]:
    saida = []
    for chave, o in OPCOES.items():
        c = db.get(Configuracao, chave)
        saida.append({"chave": chave, **o, "valor": c.valor if c else o["padrao"],
                      "alterada_por": c.alterada_por if c else None, "alterada_em": c.alterada_em if c else None})
    return saida
