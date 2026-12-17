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
class TunnelProgress:
    """Dados de diagnóstico sem URL, token ou saída do subprocesso."""

    attempt: int
    total_attempts: int
    started: float
    stage: str = "requesting"
    issue: str = ""
    http_status: int | None = None
    url_at: float | None = None
    dns_at: float | None = None
    https_at: float | None = None
    ready_at: float | None = None
    ended_at: float | None = None
    total_at: float | None = None
    previous: "TunnelProgress | None" = None


@dataclass(frozen=True, slots=True)
class BridgeStatus:
    state: BridgeState = BridgeState.IDLE
    deadline: float | None = None
    url: str = field(default="", repr=False)
    token: str = field(default="", repr=False)
    issue: str = ""
    tunnel_progress: TunnelProgress | None = None
