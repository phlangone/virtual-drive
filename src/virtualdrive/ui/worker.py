"""Ponte de sinais Qt para a thread asyncio única de simulação e comunicação."""
import asyncio
import threading
from time import monotonic

from PySide6.QtCore import QObject, Signal

from virtualdrive.bridge.status import BridgeState, BridgeStatus
from virtualdrive.controller import Session


class Worker(QObject):
    snapshot = Signal(object)
    error = Signal(str)
    bridge_changed = Signal(object)
    closed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._loop = None
        self._queue = None
        self._ready = threading.Event()
        self._bridge = None
        self._bridge_task = None
        self._shutdown_requested = threading.Event()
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
            while not self._shutdown_requested.is_set():
                try:
                    command, args = await asyncio.wait_for(self._queue.get(), 0.02)
                except asyncio.TimeoutError:
                    command = None
                if command == "shutdown":
                    break
                if command:
                    try:
                        if command == "bridge_start":
                            self._start_bridge(session, *args)
                        elif command == "bridge_stop":
                            self._request_bridge_stop()
                        else:
                            if command == "stop" or (command == "pause" and args[0]):
                                self._request_bridge_stop()
                            await session.dispatch(command, *args)
                    except Exception as exc:
                        self.error.emit(str(exc))
                session.tick_idle()
                now = monotonic()
                if command or now-last >= 0.10:
                    self.snapshot.emit(session.snapshot())
                    last = now
        finally:
            self._request_bridge_stop()
            try:
                if self._bridge_task is not None:
                    await self._bridge_task
            finally:
                await session.stop()

    def _start_bridge(self, session, http_port, ttl, use_tunnel, binary):
        if self._bridge_task is not None and not self._bridge_task.done():
            return
        try:
            # As dependências opcionais não participam da inicialização da GUI.
            from virtualdrive.bridge.modbus_client import UNIT_ID
            from virtualdrive.bridge.security import LOOPBACK
            from virtualdrive.bridge.service import BridgeService
        except ImportError:
            self.bridge_changed.emit(BridgeStatus(BridgeState.FAILED, issue="dependencies"))
            return

        endpoint = session.tcp_endpoint()
        if endpoint is None or endpoint.host != LOOPBACK or endpoint.unit_id != UNIT_ID or endpoint.paused:
            self.bridge_changed.emit(BridgeStatus(BridgeState.FAILED, issue="modbus"))
            return
        if http_port == endpoint.port:
            self.bridge_changed.emit(BridgeStatus(BridgeState.FAILED, issue="same_port"))
            return
        try:
            self._bridge = BridgeService(http_port, endpoint.port, ttl, use_tunnel=use_tunnel,
                                         binary=binary, notify=self.bridge_changed.emit)
        except (ValueError, OSError):
            self.bridge_changed.emit(BridgeStatus(BridgeState.FAILED, issue="http_start"))
            return
        self._bridge_task = asyncio.create_task(self._run_bridge())

    async def _run_bridge(self):
        try:
            await self._bridge.run()
        except Exception:
            self.bridge_changed.emit(BridgeStatus(BridgeState.FAILED, issue="http_start"))
        finally:
            self._bridge = None

    def _request_bridge_stop(self):
        if self._bridge is not None:
            self._bridge.stop()

    def submit(self, command, *args):
        if not self._ready.wait(0.5) or self._loop is None or self._loop.is_closed():
            self.error.emit("Simulation worker is unavailable")
            return
        try:
            self._loop.call_soon_threadsafe(self._queue.put_nowait, (command, args))
        except RuntimeError as exc:
            self.error.emit(str(exc))

    def shutdown(self):
        self._shutdown_requested.set()
        if self._ready.is_set() and self._thread.is_alive():
            self.submit("shutdown")
