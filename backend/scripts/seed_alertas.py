"""Cria alertas de DEMONSTRAÇÃO a partir das áreas da previsão 1.

Para cada ação (evacuar, preparar_saida, atencao) cria um alerta com as
microrregiões cujo polígono intersecta (ST_Intersects) as áreas dessa ação na
previsão 1. Cada microrregião entra só no alerta da sua ação mais grave.

- origem = demonstracao (o app mostra o selo "Demonstração");
- abrigo_indicado fica vazio: não há abrigos cadastrados e não inventamos nomes;
- idempotente: apaga só os alertas de demonstração anteriores e recria tudo
  numa única transação. Alertas da Defesa Civil nunca são tocados.

Uso (na pasta backend, com o .venv ativo), depois de seed_previsao e seed_microrregioes:
    python -m scripts.seed_alertas
"""

import sys

from sqlalchemy import delete, func, select

from app.config.database import SessionLocal
from app.models.alerta import Alerta, AlertaMicrorregiao, OrigemAlerta, TipoAlerta
from app.models.microrregiao import Microrregiao
from app.models.previsao import Acao, Previsao, PrevisaoArea

PREVISAO_ID = 1

# Da mais grave para a menos grave.
ORDEM_GRAVIDADE = [Acao.evacuar, Acao.preparar_saida, Acao.atencao]

AVISO_DEMO = f"Alerta de demonstração gerado a partir da previsão {PREVISAO_ID}; não é um aviso oficial."

CONTEUDO = {
    Acao.evacuar: {
        "tipo": TipoAlerta.evacuacao,
        "titulo": "Evacuação recomendada",
        "mensagem": (
            "A previsão indica alto risco de alagamento nestas microrregiões. "
            "Saia para uma área alta ou para um abrigo oficial. " + AVISO_DEMO
        ),
        "orientacoes": [
            "Saia agora para uma área alta ou um abrigo oficial.",
            "Desligue o disjuntor de energia e feche o registro de gás.",
            "Leve documentos pessoais e medicamentos de uso contínuo.",
            "Em emergência, ligue 199 (Defesa Civil) ou 193 (Bombeiros).",
        ],
    },
    Acao.preparar_saida: {
        "tipo": TipoAlerta.alerta_cheia,
        "titulo": "Prepare a saída",
        "mensagem": (
            "A previsão indica risco de alagamento nestas microrregiões. "
            "Prepare-se para sair se a água subir. " + AVISO_DEMO
        ),
        "orientacoes": [
            "Separe documentos, remédios e água potável.",
            "Eleve móveis e eletrodomésticos.",
            "Combine com a família um ponto de encontro em área alta.",
        ],
    },
    Acao.atencao: {
        "tipo": TipoAlerta.alerta_cheia,
        "titulo": "Atenção para alagamentos",
        "mensagem": (
            "A previsão indica possibilidade de alagamento em partes destas "
            "microrregiões. Acompanhe os avisos. " + AVISO_DEMO
        ),
        "orientacoes": [
            "Acompanhe os avisos da Defesa Civil.",
            "Deixe uma mochila de emergência pronta.",
            "Evite atravessar ruas alagadas.",
        ],
    },
}


def main() -> None:
    with SessionLocal() as db:
        if db.get(Previsao, PREVISAO_ID) is None:
            sys.exit(f"Previsão {PREVISAO_ID} não existe. Rode antes: python -m scripts.seed_previsao")
        if db.scalar(select(func.count()).select_from(Microrregiao)) == 0:
            sys.exit("Nenhuma microrregião no banco. Rode antes: python -m scripts.seed_microrregioes")

        # Pares (microrregião, ação) onde a microrregião intersecta uma área da previsão.
        pares = db.execute(
            select(Microrregiao.id, PrevisaoArea.acao)
            .join(PrevisaoArea, func.ST_Intersects(Microrregiao.geom, PrevisaoArea.geom))
            .where(PrevisaoArea.previsao_id == PREVISAO_ID)
            .distinct()
        ).all()

        # Ação mais grave de cada microrregião.
        mais_grave: dict[int, Acao] = {}
        for microrregiao_id, acao in pares:
            atual = mais_grave.get(microrregiao_id)
            if atual is None or ORDEM_GRAVIDADE.index(acao) < ORDEM_GRAVIDADE.index(atual):
                mais_grave[microrregiao_id] = acao

        removidos = db.execute(
            delete(Alerta).where(Alerta.origem == OrigemAlerta.demonstracao)
        ).rowcount

        resumo = []
        for acao in ORDEM_GRAVIDADE:
            ids = sorted(m for m, a in mais_grave.items() if a == acao)
            if not ids:
                continue
            conteudo = CONTEUDO[acao]
            db.add(
                Alerta(
                    previsao_id=PREVISAO_ID,
                    tipo=conteudo["tipo"],
                    titulo=conteudo["titulo"],
                    mensagem=conteudo["mensagem"],
                    orientacoes=conteudo["orientacoes"],
                    abrigo_indicado=None,
                    origem=OrigemAlerta.demonstracao,
                    microrregioes=[
                        AlertaMicrorregiao(microrregiao_id=m, acao=acao) for m in ids
                    ],
                )
            )
            resumo.append(f"{acao.value}: {len(ids)} microrregiões")

        db.commit()

    print(f"{removidos} alertas de demonstração antigos removidos.")
    print("Alertas criados -> " + ("; ".join(resumo) if resumo else "nenhum (sem interseções)"))


if __name__ == "__main__":
    main()
