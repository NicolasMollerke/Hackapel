"""Fase 9: SOS repetido, abuso dos endpoints públicos e entradas fora do lugar.

Um SOS nunca é descartado: o que passa do limite é gravado, agrupado e marcado para uma pessoa conferir.
"""

from datetime import datetime, timedelta, timezone

import pytest

from app.models.operacoes import Ocorrencia
from app.services import limite

AGORA = datetime.now(timezone.utc)
APARELHO = "aparelho-anonimo-0001"


def sos(n: int, **troca) -> dict:
    return {"chave_cliente": f"pedido-{n:04d}-1234567890", "aparelho": APARELHO, "tipo": "socorro",
            "lat": -31.7702, "lon": -52.3128, "criada_em": AGORA.isoformat(), **troca}


@pytest.fixture(autouse=True)
def demo(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "1")


def _todas(api, como):
    return api.get("/ocorrencias", headers=como("revisao")).json()


# ---- Caso conhecido: cada toque criava um pedido novo


def test_dez_toques_do_mesmo_aparelho_viram_um_pedido(api, como, banco):
    """Antes: dez toques, dez chaves, dez registros na fila da Defesa Civil."""
    respostas = [api.post("/publico/ocorrencias", json=sos(i)) for i in range(10)]
    assert [r.status_code for r in respostas] == [201] + [200] * 9
    assert len({r.json()["protocolo"] for r in respostas}) == 1
    with banco() as db:
        assert db.query(Ocorrencia).count() == 1
    o = _todas(api, como)[0]
    assert o["toques"] == 10 and len(o["historico"]) == 10
    assert o["ultima_em"] >= o["recebida_em"]
    # Toda chave usada pelo aparelho acompanha o mesmo pedido.
    assert {api.get(f"/publico/ocorrencias/{sos(i)['chave_cliente']}").json()["protocolo"] for i in range(10)} == {o["id"]}


def test_ainda_preciso_de_ajuda_atualiza_o_mesmo_pedido(api, como):
    primeiro = api.post("/publico/ocorrencias", json=sos(1))
    assert primeiro.status_code == 201
    depois = (AGORA + timedelta(minutes=5)).isoformat()
    r = api.post("/publico/ocorrencias", json=sos(1, toques=2, lat=-31.7710, lon=-52.3140, atualizada_em=depois))
    assert r.status_code == 200 and r.json()["toques"] == 2
    # Reenvio igual (fila offline) não conta outro toque.
    assert api.post("/publico/ocorrencias", json=sos(1, toques=2, lat=-31.7710, lon=-52.3140)).json()["toques"] == 2
    o = _todas(api, como)[0]
    assert (o["toques"], o["lat"], o["lon"]) == (2, -31.7710, -52.3140)
    assert o["historico"][0]["lat"] == -31.7702  # a primeira posição continua no histórico


def test_pedido_encerrado_libera_um_novo(api, como):
    api.post("/publico/ocorrencias", json=sos(1))
    o = _todas(api, como)[0]
    h = como("revisao")
    o = api.patch(f"/ocorrencias/{o['id']}", json={"versao": o["versao"], "situacao": "em_atendimento"}, headers=h).json()
    api.patch(f"/ocorrencias/{o['id']}", json={"versao": o["versao"], "situacao": "atendida", "motivo": "Resgatados"}, headers=h)
    assert api.post("/publico/ocorrencias", json=sos(2)).status_code == 201
    assert len(_todas(api, como)) == 2


def test_aparelhos_diferentes_no_mesmo_lugar_ficam_separados_e_sinalizados(api, como):
    api.post("/publico/ocorrencias", json=sos(1))
    api.post("/publico/ocorrencias", json=sos(2, aparelho="aparelho-anonimo-0002"))
    a, b = _todas(api, como)
    assert a["proximas"] == [b["id"]] and b["proximas"] == [a["id"]]
    assert "aparelho" not in a  # o identificador do aparelho não sai da API


# ---- Limite de requisições


def test_sos_acima_do_limite_e_gravado_e_marcado(api, como, banco, monkeypatch):
    monkeypatch.setattr(limite, "ENVIO_IP", limite.Regra(3, 600))
    respostas = [api.post("/publico/ocorrencias", json=sos(i, aparelho=f"aparelho-anonimo-{i:04d}")) for i in range(5)]
    assert [r.status_code for r in respostas] == [201, 201, 201, 429, 429]
    assert all(int(r.headers["Retry-After"]) >= 1 for r in respostas[3:])
    assert all(r.json()["protocolo"] for r in respostas)  # gravado mesmo com 429
    with banco() as db:
        assert db.query(Ocorrencia).count() == 5
    marcadas = [o for o in _todas(api, como) if "acima_do_limite" in o["marcas"]]
    assert len(marcadas) == 2


def test_relato_acima_do_limite_recebe_429_e_nao_grava(api, banco, monkeypatch):
    monkeypatch.setattr(limite, "ENVIO_APARELHO", limite.Regra(2, 600))
    relato = lambda i: sos(i, tipo="relato", descricao="Rua cheia")  # noqa: E731
    codigos = [api.post("/publico/ocorrencias", json=relato(i)).status_code for i in range(3)]
    assert codigos == [201, 201, 429]
    with banco() as db:
        assert db.query(Ocorrencia).count() == 2


def test_consultas_publicas_tem_limite(api, monkeypatch):
    monkeypatch.setattr(limite, "CONSULTA_IP", limite.Regra(3, 60))
    codigos = [api.get("/publico/abrigos").status_code for _ in range(4)]
    assert codigos == [200, 200, 200, 429]
    r = api.get("/publico/mapa")
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1


def test_memoria_do_limite_nao_cresce_sem_fim():
    regra = limite.Regra(1, 60)
    contador = limite.Contador(maximo_chaves=50)
    for i in range(500):
        contador.registrar(f"ip-{i}", regra)
    assert len(contador) <= 50


# ---- Entradas fora do lugar


def test_sos_fora_da_regiao_e_gravado_e_marcado(api, como):
    r = api.post("/publico/ocorrencias", json=sos(1, lat=-23.55, lon=-46.63))
    assert r.status_code == 201
    o = _todas(api, como)[0]
    assert "fora_da_regiao" in o["marcas"] and o["microrregiao_id"] is None


def test_relato_fora_da_regiao_e_recusado(api):
    r = api.post("/publico/ocorrencias", json=sos(1, tipo="relato", descricao="x", lat=-23.55, lon=-46.63))
    assert r.status_code == 422


def test_relogio_atrasado_do_aparelho_usa_a_hora_de_chegada(api, como):
    api.post("/publico/ocorrencias", json=sos(1, criada_em="1970-01-01T00:00:00+00:00"))
    o = _todas(api, como)[0]
    assert o["criada_em"] == o["recebida_em"] and "relogio_do_aparelho" in o["marcas"]


@pytest.mark.parametrize("troca", [{"aparelho": "curto"}, {"aparelho": "com espaço 1234567890"}, {"toques": 0},
                                   {"toques": 100000}, {"precisao_m": 1e9}])
def test_entrada_invalida_do_sos(api, troca):
    assert api.post("/publico/ocorrencias", json=sos(1, **troca)).status_code == 422


def test_corpo_grande_demais_e_recusado(api):
    r = api.post("/publico/ocorrencias", content=b'{"x": "' + b"a" * 300_000 + b'"}',
                 headers={"Content-Type": "application/json"})
    assert r.status_code == 413
