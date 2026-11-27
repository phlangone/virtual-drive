"""Executar o Bridge localmente em processo próprio."""

import argparse
import asyncio
import sys

import uvicorn

from .api import create_app
from .security import HEADER_LIMIT, LOOPBACK
from .session import DEFAULT_TTL, MAX_TTL, MIN_TTL, SessionManager
from .tunnel import QuickTunnel, TunnelState


def port_number(value):
    port = int(value)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("A porta deve estar entre 1 e 65535.")
    return port


def session_ttl(value):
    ttl = int(value)
    if not MIN_TTL <= ttl <= MAX_TTL:
        raise argparse.ArgumentTypeError(f"A duração da sessão deve estar entre {MIN_TTL} e {MAX_TTL} s.")
    return ttl


class BridgeServer(uvicorn.Server):
    def __init__(self, app, session, port, *, tunnel=None):
        super().__init__(uvicorn.Config(
            app, host=LOOPBACK, port=port, workers=1, http="h11", ws="none",
            proxy_headers=False, access_log=False, log_level="error",
            limit_concurrency=32, backlog=32, timeout_keep_alive=2,
            h11_max_incomplete_event_size=HEADER_LIMIT, timeout_graceful_shutdown=8,
        ))
        self.session = session
        self.tunnel = tunnel

    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if not self.started or self.should_exit:
            return
        if self.tunnel is None:
            self._show_credentials()
        else:
            self.tunnel.start(self._show_credentials)

    def _show_credentials(self, url=None):
        if self.should_exit or (token := self.session.take_token()) is None:
            return
        if url:
            print(f"URL HTTPS detectada (prontidão ainda não verificada): {url}", flush=True)
        audience = "autorizado" if url else "local"
        print(f"Token da sessão (copie para o cliente {audience}): {token}", flush=True)

    async def _watch_tunnel(self):
        await self.tunnel.wait()
        if self.tunnel.state is TunnelState.FAILED:
            print(f"Quick Tunnel: {self.tunnel.reason}", file=sys.stderr, flush=True)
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
            if self.tunnel is not None:
                await self.tunnel.wait()


def main():
    parser = argparse.ArgumentParser(description="Bridge HTTP local do VirtualDrive.")
    parser.add_argument("--http-port", type=port_number, default=8080, help="Porta HTTP local.")
    parser.add_argument("--modbus-port", type=port_number, default=1502, help="Porta Modbus TCP local.")
    parser.add_argument("--session-ttl", type=session_ttl, default=DEFAULT_TTL, metavar="SECONDS",
                        help=f"Duração absoluta da sessão em segundos (padrão {DEFAULT_TTL}).")
    parser.add_argument("--tunnel", action="store_true", help="Inicia um Quick Tunnel HTTPS temporário.")
    parser.add_argument("--cloudflared-path", help="Caminho do executável oficial do cloudflared.")
    args = parser.parse_args()

    if args.cloudflared_path and not args.tunnel:
        parser.error("--cloudflared-path requer --tunnel.")

    if args.http_port == args.modbus_port:
        parser.error("As portas HTTP e Modbus devem ser diferentes.")

    session = SessionManager(args.session_ttl)
    tunnel = QuickTunnel(session, args.http_port, binary=args.cloudflared_path) if args.tunnel else None
    app = create_app(session=session, modbus_port=args.modbus_port, no_transform=args.tunnel)
    try:
        BridgeServer(app, session, args.http_port, tunnel=tunnel).run()
    except KeyboardInterrupt:
        # Uvicorn reapresenta SIGINT após concluir o shutdown.
        pass
    if tunnel is not None and tunnel.state is TunnelState.FAILED:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
