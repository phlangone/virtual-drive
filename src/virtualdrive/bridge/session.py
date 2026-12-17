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
    """Manter credenciais em memória e sinalizar mudanças no prazo da sessão."""

    def __init__(self, ttl=DEFAULT_TTL, *, clock=monotonic):
        if type(ttl) is not int or not MIN_TTL <= ttl <= MAX_TTL:
            raise ValueError(f"A duração da sessão deve estar entre {MIN_TTL} e {MAX_TTL} s.")
        self._ttl = ttl
        self._preparing = False
        self._probe = None
        self._clock = clock
        self._deadline = clock() + ttl
        self._token = token_urlsafe(32).encode("ascii")
        self._state = SessionState.ACTIVE
        self._changed = asyncio.Event()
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
        self._token = self._probe = None
        self._changed.set()

    def revoke(self):
        """Revogar no loop proprietário, preservando a primeira causa de encerramento."""
        if self.state is SessionState.ACTIVE:
            self._invalidate(SessionState.REVOKED)

    def take_token(self):
        """Entregar a credencial uma vez ao operador local."""
        if self.state is not SessionState.ACTIVE or self._delivered or self._preparing:
            return None
        self._delivered = True
        return self._token.decode("ascii")

    def prepare_tunnel(self, timeout):
        """Reservar um prazo limitado para as sondas antes da sessão útil."""
        if self.state is not SessionState.ACTIVE:
            return False
        if self._delivered or self._preparing:
            raise RuntimeError("A sessão já foi utilizada.")
        self._preparing = True
        self._set_deadline(timeout)
        return True

    def start_probe(self):
        if self.state is SessionState.ACTIVE and self._preparing:
            self._probe = token_urlsafe(32).encode("ascii")
            return self._probe.decode("ascii")
        return None

    def stop_probe(self):
        self._probe = None

    def activate_tunnel(self):
        if self.state is not SessionState.ACTIVE or not self._preparing:
            return False
        self.stop_probe()
        self._preparing = False
        self._set_deadline(self._ttl)
        return True

    def _set_deadline(self, duration):
        self._deadline = self._clock() + duration
        self._changed.set()
        self._changed = asyncio.Event()

    def accepts(self, supplied, *, health=False):
        if self.state is not SessionState.ACTIVE:
            return False
        if self._preparing:
            return health and self._probe is not None and compare_digest(supplied, self._probe)
        return compare_digest(supplied, self._token)

    def require_active(self):
        if self.state is not SessionState.ACTIVE:
            raise BridgeError("unauthorized")

    async def wait_invalidated(self):
        """Acordar no vencimento ou mediante revogação, inclusive sem tráfego."""
        while self.state is SessionState.ACTIVE:
            try:
                async with asyncio.timeout(self._deadline - self._clock()):
                    await self._changed.wait()
            except TimeoutError:
                pass
