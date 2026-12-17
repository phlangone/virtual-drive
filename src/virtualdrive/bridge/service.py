"""Gerenciamento assíncrono do Bridge compartilhado pelo desktop e pela CLI."""

import asyncio
import os
import socket

import uvicorn

from .api import create_app
from .security import HEADER_LIMIT, LOOPBACK
from .session import SessionManager, SessionState
from .status import BridgeState, BridgeStatus
from .tunnel import QuickTunnel, TunnelState


class BridgeServer(uvicorn.Server):
    def __init__(self, app, session, port, *, tunnel=None, announce=None, tunnel_failed=None, tunnel_progress=None):
        super().__init__(uvicorn.Config(
            app, host=LOOPBACK, port=port, workers=1, http="h11", ws="none",
            proxy_headers=False, access_log=False, log_level="error", log_config=None,
            limit_concurrency=32, backlog=32, timeout_keep_alive=2,
            h11_max_incomplete_event_size=HEADER_LIMIT, timeout_graceful_shutdown=8,
        ))
        self.session = session
        self.tunnel = tunnel
        self.listening = asyncio.Event()
        self.stopped = False
        self.announce = announce
        self.tunnel_failed = tunnel_failed
        self.tunnel_progress = tunnel_progress

    async def startup(self, sockets=None):
        try:
            await super().startup(sockets=sockets)
        except OSError:
            self.session.revoke()
            await self.lifespan.shutdown()
            raise
        if not self.started:
            return
        self.listening.set()
        if self.should_exit:
            await self.shutdown(sockets=sockets)
            return
        if self.tunnel is None:
            self._show_credentials()
        else:
            self.tunnel.start(self._show_credentials, progress=self.tunnel_progress)

    def _show_credentials(self, url=None):
        if self.should_exit or (token := self.session.take_token()) is None:
            return
        if self.announce is not None:
            self.announce(url, token)

    async def _watch_tunnel(self):
        await self.tunnel.wait()
        if self.tunnel.state is TunnelState.FAILED:
            if self.tunnel_failed is not None:
                self.tunnel_failed(self.tunnel.reason)
            self.should_exit = True

    def handle_exit(self, sig, frame):
        # Uvicorn executa este handler de sinal Python na mesma thread do loop.
        # Agendar evita intercalar a revogação entre a admissão e o envio síncrono.
        self.loop.call_soon(self.session.revoke)
        super().handle_exit(sig, frame)

    async def serve(self, sockets=None):
        self.loop = asyncio.get_running_loop()
        await super().serve(sockets=sockets)

    async def main_loop(self):
        if self.tunnel is None:
            await super().main_loop()
            return
        watcher = asyncio.create_task(self._watch_tunnel())
        try:
            await super().main_loop()
        finally:
            self.session.revoke()
            await watcher

    async def shutdown(self, sockets=None):
        self.session.revoke()
        try:
            await super().shutdown(sockets=sockets)
        finally:
            self.stopped = True
            if self.tunnel is not None:
                await self.tunnel.wait()


class BridgeService:
    """Uma execução do Bridge, de propriedade de um único loop asyncio."""

    def __init__(self, http_port, modbus_port, ttl, *, use_tunnel=False, binary=None,
                 notify, tunnel_factory=QuickTunnel):
        if not 1 <= http_port <= 65535 or http_port == modbus_port:
            raise ValueError("Porta HTTP inválida ou igual à porta Modbus.")
        self.port = http_port
        self.notify = notify
        self.session = SessionManager(ttl)
        self.tunnel = tunnel_factory(self.session, http_port, binary=binary) if use_tunnel else None
        app = create_app(session=self.session, modbus_port=modbus_port, no_transform=use_tunnel)
        self.server = BridgeServer(app, self.session, http_port, tunnel=self.tunnel, announce=self._ready,
                                   tunnel_progress=self._searching)
        self._stopping = False

    def _searching(self, progress):
        self.notify(BridgeStatus(BridgeState.STARTING, tunnel_progress=progress))

    def _ready(self, url, token):
        state = BridgeState.TUNNEL if url else BridgeState.LOCAL
        self.notify(BridgeStatus(state, self.session.deadline,
                                 url or f"http://{LOOPBACK}:{self.port}/api/v1", token,
                                 tunnel_progress=self.tunnel.progress if self.tunnel else None))

    def stop(self):
        """Revogar no mesmo turno antes de aguardar qualquer limpeza."""
        self.session.revoke()
        self._announce_stop()

    def _announce_stop(self):
        if not self._stopping:
            self._stopping = True
            self.notify(BridgeStatus(BridgeState.STOPPING))

    async def _watch_session(self):
        await self.session.wait_invalidated()
        self._announce_stop()
        # Esperar startup terminar evita que Uvicorn pule o próprio shutdown.
        await self.server.listening.wait()
        self.server.should_exit = True

    async def run(self):
        issue = ""
        watcher = None
        try:
            if self.session.state is SessionState.ACTIVE:
                self.notify(BridgeStatus(BridgeState.STARTING, None if self.tunnel else self.session.deadline))
                with socket.socket() as listener:
                    try:
                        if os.name == "nt":
                            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                        else:
                            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                        listener.bind((LOOPBACK, self.port))
                    except OSError:
                        issue = "http_port"
                    else:
                        watcher = asyncio.create_task(self._watch_session())
                        try:
                            await self.server.serve(sockets=[listener])
                            if not self.server.started:
                                issue = "http_start"
                        finally:
                            if self.server.started and not self.server.stopped:
                                await self.server.shutdown(sockets=[listener])
        except Exception:
            issue = "http_start"
        finally:
            self.session.revoke()
            if watcher is not None:
                watcher.cancel()
                await asyncio.gather(watcher, return_exceptions=True)
            if self.tunnel is not None:
                await self.tunnel.wait()

        if self.tunnel is not None and self.tunnel.state is TunnelState.FAILED:
            issue = self.tunnel.failure_code
        state = BridgeState.IDLE
        if issue:
            state = BridgeState.FAILED
        elif self.session.state is SessionState.EXPIRED:
            state = BridgeState.EXPIRED
        self.notify(BridgeStatus(state, issue=issue,
                                 tunnel_progress=self.tunnel.progress if self.tunnel else None))
