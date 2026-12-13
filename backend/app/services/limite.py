"""Limite de requisições por IP e por aparelho nos endpoints públicos.

Fica na memória do processo: com mais de um processo (workers), cada um conta o seu. A memória é limitada:
passando de `maximo_chaves`, as chaves mais antigas saem primeiro.
"""

import math
import os
import threading
import time
from collections import OrderedDict, deque
from dataclasses import dataclass

from fastapi import HTTPException, Request


@dataclass(frozen=True)
class Regra:
    maximo: int
    janela_s: float


CONSULTA_IP = Regra(120, 60)  # leituras públicas (mapa, abrigos, situação, acompanhamento)
ENVIO_IP = Regra(60, 600)  # pedidos e relatos: uma rede de abrigo pode ter muita gente
ENVIO_APARELHO = Regra(30, 600)


class Contador:
    def __init__(self, maximo_chaves: int = 20_000):
        self._vezes: OrderedDict[str, deque[float]] = OrderedDict()
        self._trava = threading.Lock()
        self.maximo_chaves = maximo_chaves

    def __len__(self) -> int:
        return len(self._vezes)

    def registrar(self, chave: str, regra: Regra, agora: float | None = None) -> int | None:
        """Conta mais uma. Devolve em quantos segundos dá para tentar de novo, se passou do limite."""
        agora = time.monotonic() if agora is None else agora
        with self._trava:
            vezes = self._vezes.pop(chave, None) or deque()
            while vezes and agora - vezes[0] >= regra.janela_s:
                vezes.popleft()
            vezes.append(agora)
            self._vezes[chave] = vezes  # vai para o fim: a mais recente
            while len(self._vezes) > self.maximo_chaves:
                self._vezes.popitem(last=False)
            if len(vezes) <= regra.maximo:
                return None
            return max(1, math.ceil(regra.janela_s - (agora - vezes[-regra.maximo - 1])))

    def ver(self, chave: str, regra: Regra, agora: float | None = None) -> int | None:
        """Sem contar: se já está no limite, em quantos segundos libera."""
        agora = time.monotonic() if agora is None else agora
        with self._trava:
            vezes = [t for t in self._vezes.get(chave, ()) if agora - t < regra.janela_s]
        if len(vezes) < regra.maximo:
            return None
        return max(1, math.ceil(regra.janela_s - (agora - vezes[-regra.maximo])))

    def esquecer(self, chave: str) -> None:
        with self._trava:
            self._vezes.pop(chave, None)

    def zerar(self) -> None:
        with self._trava:
            self._vezes.clear()

    clear = zerar


_contador = Contador()


def zerar() -> None:
    _contador.zerar()


def ip(request: Request) -> str:
    """Atrás de um proxy (CONFIAR_PROXY=1), vale o primeiro endereço de X-Forwarded-For."""
    if os.getenv("CONFIAR_PROXY") == "1" and (encaminhado := request.headers.get("x-forwarded-for")):
        return encaminhado.split(",")[0].strip()
    return request.client.host if request.client else "desconhecido"


def contar(chave: str, regra: Regra) -> int | None:
    return _contador.registrar(chave, regra)


def recusar(espera: int, texto: str = "Muitas consultas seguidas. Tente de novo em instantes") -> HTTPException:
    return HTTPException(status_code=429, detail=texto, headers={"Retry-After": str(espera)})


def consulta_publica(request: Request) -> None:
    """Dependência das leituras públicas."""
    if espera := contar(f"consulta:{ip(request)}", CONSULTA_IP):
        raise recusar(espera)


def envio_publico(request: Request, aparelho: str | None) -> int | None:
    """Conta um envio do app. Devolve a espera se o IP ou o aparelho passou do limite (sem recusar: SOS entra sempre)."""
    esperas = [contar(f"envio:{ip(request)}", ENVIO_IP)]
    if aparelho:
        esperas.append(contar(f"aparelho:{aparelho}", ENVIO_APARELHO))
    return max((e for e in esperas if e), default=None)
