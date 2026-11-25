"""Temporização, captura de pacotes e propriedade dos adaptadores compartilhadas."""
import asyncio
from collections import deque
from contextlib import suppress
from dataclasses import dataclass
from time import monotonic


@dataclass(frozen=True)
class PacketTrace:
    timestamp: float
    sending: bool
    data: bytes


class AdapterRuntime:
    """Um loop proprietário e um transporte ativo por instância de inversor."""
    def __init__(self, drive, source):
        self.drive = drive
        self.source = source
        self.context = None
        self._server = None
        self._tick_task = None
        self.traces = deque(maxlen=500)

    def _claim(self):
        if getattr(self.drive, "_active_adapter", None) is not None:
            raise RuntimeError("Stop the active adapter first")
        if self.drive.transport not in (None, self.source):
            raise RuntimeError("Stop the other transport before starting")
        self.drive._active_adapter = self

    def _release(self):
        if getattr(self.drive, "_active_adapter", None) is self:
            self.drive._active_adapter = None

    def _trace(self, sending, packet):
        self.traces.append(PacketTrace(monotonic(), sending, bytes(packet)))
        return packet

    def pause(self, paused=True):
        if self.context is None:
            raise RuntimeError("Adapter not started")
        self.context.paused = bool(paused)

    async def _tick_loop(self):
        loop = asyncio.get_running_loop()
        previous = loop.time()
        while True:
            await asyncio.sleep(0.02)
            now = loop.time()
            remaining = now - previous
            previous = now
            while remaining > 0.020000001:
                self.drive.tick(0.02)
                remaining -= 0.02
            self.drive.tick(max(remaining, 0))

    async def _start_server(self, server):
        try:
            await server.serve_forever(background=True)
            self.drive.set_transport(self.source)
        except BaseException:
            await server.shutdown()
            raise
        self._server = server
        self._tick_task = asyncio.create_task(self._tick_loop())

    async def stop(self):
        try:
            if self._tick_task is not None:
                self._tick_task.cancel()
                with suppress(asyncio.CancelledError):
                    await self._tick_task
        finally:
            self._tick_task = None
            try:
                if self._server is not None:
                    await self._server.shutdown()
                    self.drive.set_transport(None)
            finally:
                self._server = None
                self.context = None
                self._release()
