"""Ponte de sinais Qt para a thread asyncio única de simulação e comunicação."""
import asyncio
import threading
from time import monotonic

from PySide6.QtCore import QObject, Signal

from virtualdrive.controller import Session


class Worker(QObject):
    snapshot = Signal(object)
    error = Signal(str)
    closed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._loop = None
        self._queue = None
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, name="VirtualDrive owner", daemon=True)
        self._thread.start()

    def _run(self):
        try:
            asyncio.run(self._main())
        except Exception as exc:
            self.error.emit(str(exc))
        finally:
            self._ready.set()
            self.closed.emit()

    async def _main(self):
        session = Session()
        self._loop = asyncio.get_running_loop()
        self._queue = asyncio.Queue()
        self._ready.set()
        last = 0.0
        try:
            while True:
                try:
                    command, args = await asyncio.wait_for(self._queue.get(), 0.02)
                except asyncio.TimeoutError:
                    command = None
                if command == "shutdown":
                    break
                if command:
                    try:
                        await session.dispatch(command, *args)
                    except Exception as exc:
                        self.error.emit(str(exc))
                session.tick_idle()
                now = monotonic()
                if command or now-last >= 0.10:
                    self.snapshot.emit(session.snapshot())
                    last = now
        finally:
            await session.stop()

    def submit(self, command, *args):
        if not self._ready.wait(0.5) or self._loop is None or self._loop.is_closed():
            self.error.emit("Simulation worker is unavailable")
            return
        try:
            self._loop.call_soon_threadsafe(self._queue.put_nowait, (command, args))
        except RuntimeError as exc:
            self.error.emit(str(exc))

    def shutdown(self):
        if self._thread.is_alive():
            self.submit("shutdown")
