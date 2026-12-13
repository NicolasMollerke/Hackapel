"""Limpeza de 30 dias: apaga detalhes de rodadas sem decisão e preserva o resto."""

from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.models.execucao import ExecucaoModelo
from app.models.previsao import Previsao, StatusPrevisao
from scripts import limpar_banco


@pytest.fixture
def db(banco, monkeypatch):
    """A rodada salva, com 60 dias de idade."""
    monkeypatch.setattr(limpar_banco, "SessionLocal", banco)
    with banco() as sessao:
        sessao.scalars(select(ExecucaoModelo)).first().iniciada_em -= timedelta(days=60)
        sessao.commit()
        yield sessao


def execucao(db):
    db.expire_all()
    return db.scalars(select(ExecucaoModelo)).first()


def total(db):
    return db.scalar(select(func.count()).select_from(Previsao))


def test_limpa_e_guarda_os_pares_do_aprendizado(db):
    assert total(db) == 63
    limpar_banco.limpar(30, dry_run=True)
    assert total(db) == 63
    limpar_banco.limpar(30, dry_run=False)
    assert total(db) == 0
    antiga = execucao(db)
    assert antiga.limpa_em and antiga.painel is None
    assert len(antiga.resumo["nivel_previsto"]) == 9


def test_rodada_com_decisao_fica_inteira(db):
    db.scalars(select(Previsao)).first().status = StatusPrevisao.rejeitada
    db.commit()
    limpar_banco.limpar(30, dry_run=False)
    assert total(db) == 63


def test_resumo_calculado_aceita_cenarios_sem_nome_antigo(db):
    cenarios = {p["cenario"] for p in limpar_banco.resumo_do_banco(db, execucao(db).id)["previsoes"]}
    assert cenarios == set("ABCDEFG")
