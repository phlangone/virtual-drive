"""Asynchronous single-device Modbus RTU server using PyModbus."""
import asyncio
from collections import deque
from contextlib import suppress
from dataclasses import dataclass
from time import monotonic

from pymodbus.server import ModbusSerialServer
from serial.tools.list_ports import comports

from virtualdrive.core.parameters import Source
from .modbus import AddressedContext, device_identity, restrict_functions

BAUD_RATES = (9600, 19200, 38400)
BYTE_FORMATS = (("N", 1), ("E", 1), ("O", 1), ("N", 2), ("E", 2), ("O", 2))


@dataclass(frozen=True)
class SerialSettings:
    port: str
    unit_id: int
    baudrate: int
    parity: str
    stopbits: int

    @classmethod
    def from_drive(cls, drive, port):
        if not port:
            raise ValueError("Select a serial port")
        read = lambda address: drive.store.read_raw(address)[0]
        parity, stopbits = BYTE_FORMATS[read(311)]
        return cls(port, read(308), BAUD_RATES[read(310)], parity, stopbits)


@dataclass(frozen=True)
class PacketTrace:
    timestamp: float
    sending: bool
    data: bytes


def available_ports():
    return sorted(port.device for port in comports())


class RtuAdapter:
    """All model and adapter operations run in the same asyncio owner loop."""
    def __init__(self, drive, port, *, handle_local_echo=False):
        self.drive = drive
        self.port = port
        self.handle_local_echo = handle_local_echo
        self.settings = None
        self.context = None
        self._server = None
        self._tick_task = None
        self.traces = deque(maxlen=500)

    def _trace(self, sending, packet):
        self.traces.append(PacketTrace(monotonic(), sending, bytes(packet)))
        return packet

    @property
    def restart_required(self):
        return self.settings is not None and SerialSettings.from_drive(
            self.drive, self.port) != self.settings

    def pause(self, paused=True):
        """Suppress requests and responses without closing the serial port."""
        if self.context is None:
            raise RuntimeError("RTU not started")
        self.context.paused = bool(paused)

    async def _tick_loop(self):
        loop = asyncio.get_running_loop()
        previous = loop.time()
        while True:
            await asyncio.sleep(0.02)
            now = loop.time()
            remaining = now-previous
            previous = now
            # Keep the integration step small, including after scheduler jitter.
            while remaining > 0.020000001:
                self.drive.tick(0.02)
                remaining -= 0.02
            self.drive.tick(max(remaining, 0))

    async def start(self):
        if self._server is not None:
            raise RuntimeError("RTU already started")
        if self.drive.transport not in (None, Source.RTU):
            raise RuntimeError("Stop the other transport before starting RTU")
        self.settings = SerialSettings.from_drive(self.drive, self.port)
        self.context = AddressedContext(self.drive, self.settings.unit_id, Source.RTU)
        cfg = self.settings
        server = ModbusSerialServer(
            self.context, port=cfg.port, baudrate=cfg.baudrate,
            bytesize=8, parity=cfg.parity, stopbits=cfg.stopbits,
            ignore_missing_devices=True, broadcast_enable=False,
            identity=device_identity(), trace_packet=self._trace,
            trace_pdu=restrict_functions, handle_local_echo=self.handle_local_echo,
            reconnect_delay=0,
        )
        try:
            await server.serve_forever(background=True)
        except BaseException:
            await server.shutdown()
            self.context = self.settings = None
            raise
        self.drive.set_transport(Source.RTU)
        self._server = server
        self._tick_task = asyncio.create_task(self._tick_loop())

    async def stop(self):
        if self._tick_task is not None:
            self._tick_task.cancel()
            with suppress(asyncio.CancelledError):
                await self._tick_task
            self._tick_task = None
        if self._server is not None:
            await self._server.shutdown()
            self._server = None
            self.drive.set_transport(None)
        self.context = self.settings = None
