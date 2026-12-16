"""Estado imutável da integração externa, sem dependências opcionais."""

from dataclasses import dataclass, field
from enum import Enum


MIN_TTL = 10
MAX_TTL = 28800
DEFAULT_TTL = 7200


class BridgeState(Enum):
    IDLE = "idle"
    STARTING = "starting"
    LOCAL = "local"
    TUNNEL = "tunnel"
    STOPPING = "stopping"
    EXPIRED = "expired"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class BridgeStatus:
    state: BridgeState = BridgeState.IDLE
    deadline: float | None = None
    url: str = field(default="", repr=False)
    token: str = field(default="", repr=False)
    issue: str = ""
    attempt: int = 0
    total_attempts: int = 0
