"""Modbus TCP server, using the same register context as RTU."""
import asyncio
from dataclasses import dataclass
from ipaddress import IPv4Address

from pymodbus.server import ModbusTcpServer

from virtualdrive.core.parameters import Source
from .modbus import AddressedContext, device_identity, restrict_functions
from .runtime import AdapterRuntime


@dataclass(frozen=True)
class TcpSettings:
    host: str = "127.0.0.1"
    port: int = 502
    unit_id: int = 1

    def __post_init__(self):
        IPv4Address(self.host)
        if type(self.port) is not int or not 0 <= self.port <= 65535:
            raise ValueError("TCP port must be 0..65535 (0 for tests)")
        if type(self.unit_id) is not int or not 0 <= self.unit_id <= 255:
            raise ValueError("TCP unit ID must be 0..255")


class _RejectConnection(asyncio.Protocol):
    def connection_made(self, transport):
        transport.close()


class LimitedTcpServer(ModbusTcpServer):
    """Bound admission using the pinned PyModbus 3.11.4 transport hook.

    Reject before the library registers a fifth request handler. The normal
    PyModbus path owns connection cleanup, decoding and response framing.
    """
    MAX_CLIENTS = 4

    def handle_new_connection(self):
        if len(self.active_connections) >= self.MAX_CLIENTS:
            return _RejectConnection()
        return super().handle_new_connection()


class TcpAdapter(AdapterRuntime):
    def __init__(self, drive, settings=None):
        super().__init__(drive, Source.TCP)
        self.settings = settings if settings is not None else TcpSettings()

    @property
    def restart_required(self):
        return False  # Ethernet register settings never change host binding.

    @property
    def bound_port(self):
        if self._server is None:
            raise RuntimeError("TCP not started")
        return self._server.transport.sockets[0].getsockname()[1]

    @property
    def client_count(self):
        return len(self._server.active_connections) if self._server else 0

    def disconnect_clients(self):
        if self._server is None:
            raise RuntimeError("TCP not started")
        for handler in tuple(self._server.active_connections.values()):
            handler.close()

    async def start(self):
        self._claim()
        try:
            cfg = self.settings
            self.context = AddressedContext(self.drive, cfg.unit_id, Source.TCP)
            server = LimitedTcpServer(
                self.context, address=(cfg.host, cfg.port),
                ignore_missing_devices=True, broadcast_enable=False,
                identity=device_identity(), trace_packet=self._trace,
                trace_pdu=restrict_functions,
            )
            await self._start_server(server)
        except BaseException:
            self.context = None
            self._release()
            raise
