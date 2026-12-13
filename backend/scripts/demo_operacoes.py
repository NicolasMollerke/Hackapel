"""Dados FICTÍCIOS de operações para a demonstração local. Tudo é marcado como fictício no banco e na tela.

Nomes e contatos são inventados. Os pontos no mapa são só posições dentro da cidade: não são abrigos reais.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.operacoes import Abrigo, Ocorrencia, Voluntario
from app.repositories import operacoes_repositories as repo
from app.schemas import operacoes as s

ABRIGOS = [
    {"nome": "Abrigo Fictício Norte", "endereco": "Endereço de exemplo, Três Vendas", "lat": -31.7205, "lon": -52.3455,
     "situacao": "aberto", "capacidade": 120, "acessivel": True, "aceita_animais": True,
     "recursos": ["cozinha", "banho quente", "enfermagem"], "necessidades": ["colchões", "fraldas"], "ocupacao": 46},
    {"nome": "Abrigo Fictício Centro", "endereco": "Endereço de exemplo, Centro", "lat": -31.7640, "lon": -52.3390,
     "situacao": "aberto", "capacidade": 80, "acessivel": True, "aceita_animais": False,
     "recursos": ["cozinha", "gerador"], "necessidades": ["água potável"], "ocupacao": 72},
    {"nome": "Abrigo Fictício São Gonçalo", "endereco": "Endereço de exemplo, São Gonçalo", "lat": -31.7715, "lon": -52.3100,
     "situacao": "preparando", "capacidade": 60, "acessivel": False, "aceita_animais": True,
     "recursos": ["banheiros"], "necessidades": ["cobertores"], "ocupacao": 0},
]
ESTOQUE = {  # abrigo -> (nome, unidade, mínimo, entrada)
    0: [("Água potável", "L", 200, 540), ("Colchões", "un", 60, 38), ("Cestas básicas", "un", 20, 45)],
    1: [("Água potável", "L", 150, 60), ("Cobertores", "un", 80, 95)],
}
VOLUNTARIOS = [("Pessoa Voluntária 1", ["motorista", "barco"], True), ("Pessoa Voluntária 2", ["motorista"], True),
               ("Pessoa Voluntária 3", ["enfermagem"], False)]
OCORRENCIAS = [  # tipo, texto, pessoas, lat, lon, minutos atrás
    ("socorro", "Água entrando em casa, tem um idoso acamado", 3, -31.7702, -52.3128, 18),
    ("socorro", "Precisamos de ajuda, água entrando", 2, -31.7699, -52.3131, 12),
    ("alagamento", "Rua alagada, carro não passa", None, -31.7760, -52.3365, 55),
    ("relato", "Vizinhos presos no telhado da casa amarela", None, -31.7735, -52.3180, 9),
    ("doacao", "Tenho 20 cobertores para doar", None, -31.7450, -52.3400, 130),
]


def criar(db: Session) -> bool:
    """Só cria se ainda não houver abrigo nem ocorrência: não mistura com o que a pessoa já registrou."""
    if db.scalars(select(Abrigo.id).limit(1)).first() or db.scalars(select(Ocorrencia.id).limit(1)).first():
        return False
    abrigos = []
    for dados in ABRIGOS:
        ocupacao = dados["ocupacao"]
        a = repo.salvar_abrigo(db, None, s.AbrigoEntrada(**{k: v for k, v in dados.items() if k != "ocupacao"}), None, ficticio=True)
        if ocupacao:
            repo.mover_pessoas(db, a.id, ocupacao)
            db.commit()
        abrigos.append(a)
    for i, itens in ESTOQUE.items():
        for nome, unidade, minimo, entrada in itens:
            item = repo.criar_item(db, s.ItemEntrada(abrigo_id=abrigos[i].id, nome=nome, unidade=unidade, minimo=minimo), None)
            repo.movimentar(db, item, s.MovimentoEntrada(tipo="doacao", quantidade=entrada, origem_destino="carga fictícia"), None)
    db.add_all(Voluntario(nome=f"{n} (fictícia)", habilidades=h, dirige=d, ficticio=True) for n, h, d in VOLUNTARIOS)
    agora = datetime.now(timezone.utc)
    for i, (tipo, texto, pessoas, lat, lon, minutos) in enumerate(OCORRENCIAS):
        repo.receber(db, s.OcorrenciaEntrada(
            chave_cliente=f"demonstracao-ficticia-{i}", tipo=tipo, descricao=texto, pessoas=pessoas, lat=lat, lon=lon,
            criada_em=agora - timedelta(minutes=minutos)), "app", ficticia=True)
    db.commit()
    return True
