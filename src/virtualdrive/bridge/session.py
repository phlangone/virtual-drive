"""Sessão local de duração absoluta, de propriedade do loop do Bridge."""

import asyncio
from enum import Enum
from secrets import compare_digest, token_urlsafe
from time import monotonic

from .errors import BridgeError
from .status import DEFAULT_TTL, MAX_TTL, MIN_TTL


class SessionState(Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"


class SessionManager:
    """Manter um único token em memória e sinalizar o fim da sessão."""

    def __init__(self, ttl=DEFAULT_TTL, *, clock=monotonic):
        if type(ttl) is not int or not MIN_TTL <= ttl <= MAX_TTL:
            raise ValueError(f"A duração da sessão deve estar entre {MIN_TTL} e {MAX_TTL} s.")
        self._clock = clock
        self._deadline = clock() + ttl
        self._token = token_urlsafe(32).encode("ascii")
        self._state = SessionState.ACTIVE
        self._invalidated = asyncio.Event()
        self._delivered = False

    @property
    def deadline(self):
        return self._deadline

    @property
    def state(self):
        if self._state is SessionState.ACTIVE and self._clock() >= self._deadline:
            self._invalidate(SessionState.EXPIRED)
        return self._state

    def _invalidate(self, state):
        self._state = state
        self._token = None
        self._invalidated.set()

    def revoke(self):
        """Revogar no loop proprietário, preservando a primeira causa de encerramento."""
        if self.state is SessionState.ACTIVE:
            self._invalidate(SessionState.REVOKED)

    def take_token(self):
        """Entregar a credencial uma vez ao operador local."""
        if self.state is not SessionState.ACTIVE or self._delivered:
            return None
        self._delivered = True
        return self._token.decode("ascii")

    def accepts(self, supplied):
        return self.state is SessionState.ACTIVE and compare_digest(supplied, self._token)

    def require_active(self):
        if self.state is not SessionState.ACTIVE:
            raise BridgeError("unauthorized")

    async def wait_invalidated(self):
        """Acordar no vencimento ou mediante revogação, inclusive sem tráfego."""
        while self.state is SessionState.ACTIVE:
            try:
                async with asyncio.timeout(self._deadline - self._clock()):
                    await self._invalidated.wait()
            except TimeoutError:
                pass
