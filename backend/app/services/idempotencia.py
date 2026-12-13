"""Idempotency-Key nas gravações da central: o mesmo pedido enviado de novo não grava de novo.

Vale para POST, PUT, PATCH e DELETE com sessão (Authorization). A resposta de sucesso fica guardada por
VALIDADE_S para a mesma sessão, método, caminho e chave; repetir devolve a mesma resposta, com o cabeçalho
`Idempotent-Replayed: true`. Dois envios iguais ao mesmo tempo: o segundo espera o primeiro. Mesma chave com
outro conteúdo: 422. Erro (4xx/5xx) não fica guardado: dá para tentar de novo.

Fica na memória do processo, como o limite de requisições. O app usa `chave_cliente` no corpo, não isto.
"""

import hashlib
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field

import anyio

METODOS = {"POST", "PUT", "PATCH", "DELETE"}
VALIDADE_S = 15 * 60
MAXIMO = 5_000
ESPERA_MAXIMA_S = 120


@dataclass
class _Entrada:
    resumo: str
    pronto: threading.Event = field(default_factory=threading.Event)
    resposta: tuple[int, list, bytes] | None = None
    expira: float = 0.0


class Idempotencia:
    def __init__(self, app):
        self.app = app
        self._guardadas: OrderedDict[str, _Entrada] = OrderedDict()
        self._trava = threading.Lock()

    def _limpar(self, agora: float) -> None:
        for ident in [i for i, e in self._guardadas.items() if e.pronto.is_set() and e.expira < agora]:
            del self._guardadas[ident]
        while len(self._guardadas) > MAXIMO:
            self._guardadas.popitem(last=False)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in METODOS:
            return await self.app(scope, receive, send)
        cabecalhos = dict(scope.get("headers") or [])
        chave, sessao = cabecalhos.get(b"idempotency-key"), cabecalhos.get(b"authorization")
        if not chave or not sessao:
            return await self.app(scope, receive, send)
        if len(chave) > 200:
            return await _json(send, 422, "Idempotency-Key longa demais")

        corpo, mais = b"", True
        while mais:
            mensagem = await receive()
            corpo += mensagem.get("body", b"")
            mais = mensagem.get("more_body", False)
        resumo = hashlib.sha256(corpo).hexdigest()
        ident = hashlib.sha256(b"\0".join([sessao, scope["method"].encode(), scope["path"].encode(), chave])).hexdigest()

        while True:
            with self._trava:
                self._limpar(time.monotonic())
                entrada = self._guardadas.get(ident)
                dono = entrada is None
                if dono:
                    entrada = self._guardadas[ident] = _Entrada(resumo)
            if dono:
                break
            if entrada.resumo != resumo:
                return await _json(send, 422, "Esta Idempotency-Key já foi usada com outro conteúdo")
            await anyio.to_thread.run_sync(entrada.pronto.wait, ESPERA_MAXIMA_S)
            if entrada.resposta is not None:
                status, cabecalhos_r, corpo_r = entrada.resposta
                await send({"type": "http.response.start", "status": status,
                            "headers": [*cabecalhos_r, (b"idempotent-replayed", b"true")]})
                await send({"type": "http.response.body", "body": corpo_r})
                return
            # O primeiro falhou e saiu da lista: este tenta como novo.

        entregue = False

        async def receber():
            nonlocal entregue
            if not entregue:
                entregue = True
                return {"type": "http.request", "body": corpo, "more_body": False}
            return await receive()

        inicio: dict = {}
        partes: list[bytes] = []

        async def enviar(mensagem):
            if mensagem["type"] == "http.response.start":
                inicio.update(mensagem)
            elif mensagem["type"] == "http.response.body":
                partes.append(mensagem.get("body", b""))
            await send(mensagem)

        try:
            await self.app(scope, receber, enviar)
        finally:
            status = inicio.get("status", 500)
            with self._trava:
                if 200 <= status < 300:
                    entrada.resposta = (status, list(inicio.get("headers", [])), b"".join(partes))
                    entrada.expira = time.monotonic() + VALIDADE_S
                else:
                    self._guardadas.pop(ident, None)
                entrada.pronto.set()


async def _json(send, status: int, texto: str) -> None:
    import json

    corpo = json.dumps({"detail": texto}, ensure_ascii=False).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(corpo)).encode())]})
    await send({"type": "http.response.body", "body": corpo})
