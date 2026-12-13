"""Fase 9: tentativas de entrada. Limite por usuário e por IP, sem dizer se o usuário existe."""

from app.services import acesso, limite


def _entrar(api, usuario, senha="errada"):
    return api.post("/sessao", json={"usuario": usuario, "senha": senha})


def test_mesma_resposta_para_usuario_inexistente_e_senha_errada(api):
    a, b = _entrar(api, "admin"), _entrar(api, "ninguem-com-este-nome")
    assert (a.status_code, a.json()) == (b.status_code, b.json()) == (401, {"detail": "Usuário ou senha incorretos"})


def test_limite_por_usuario_diz_quando_tentar_de_novo(api):
    for _ in range(acesso.MAX_FALHAS):
        _entrar(api, "admin")
    r = _entrar(api, "admin", "demo")
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1


def test_muitos_usuarios_do_mesmo_ip_tambem_param(api, monkeypatch):
    """Antes: trocando o nome a cada tentativa, o limite por usuário nunca era atingido."""
    monkeypatch.setattr(acesso, "FALHAS_IP", limite.Regra(4, 600))
    codigos = [_entrar(api, f"usuario-{i}").status_code for i in range(6)]
    assert codigos == [401] * 4 + [429] * 2
    assert _entrar(api, "admin", "demo").status_code == 429  # o IP inteiro espera


def test_memoria_das_falhas_e_limitada(api, monkeypatch):
    monkeypatch.setattr(acesso, "_falhas", limite.Contador(maximo_chaves=3))
    for i in range(6):
        _entrar(api, f"outro-{i}")
    assert len(acesso._falhas) <= 3


def test_acertar_zera_as_falhas_do_usuario(api):
    for _ in range(acesso.MAX_FALHAS - 1):
        _entrar(api, "admin")
    assert _entrar(api, "admin", "demo").status_code == 201
    for _ in range(acesso.MAX_FALHAS - 1):
        assert _entrar(api, "admin").status_code == 401
