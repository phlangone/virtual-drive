"""Executar o Bridge localmente em processo próprio."""

import argparse
import asyncio

import uvicorn

from .api import create_app
from .security import HEADER_LIMIT, LOOPBACK
from .session import DEFAULT_TTL, MAX_TTL, MIN_TTL, SessionManager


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
    def __init__(self, app, session, port):
        super().__init__(uvicorn.Config(
            app, host=LOOPBACK, port=port, workers=1, http="h11", ws="none",
            proxy_headers=False, access_log=False, log_level="error",
            limit_concurrency=32, backlog=32, timeout_keep_alive=2,
            h11_max_incomplete_event_size=HEADER_LIMIT, timeout_graceful_shutdown=8,
        ))
        self.session = session

    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if self.started and not self.should_exit and (token := self.session.take_token()) is not None:
            print(f"Token da sessão (copie para o cliente local): {token}", flush=True)

    def handle_exit(self, sig, frame):
        # Uvicorn executa este handler de sinal Python na mesma thread do loop.
        # Agendar evita intercalar a revogação entre a admissão e o envio síncrono.
        self.loop.call_soon(self.session.revoke)
        super().handle_exit(sig, frame)

    async def serve(self, sockets=None):
        self.loop = asyncio.get_running_loop()
        await super().serve(sockets=sockets)

    async def shutdown(self, sockets=None):
        self.session.revoke()
        await super().shutdown(sockets=sockets)


def main():
    parser = argparse.ArgumentParser(description="Bridge HTTP local do VirtualDrive.")
    parser.add_argument("--http-port", type=port_number, default=8080, help="Porta HTTP local.")
    parser.add_argument("--modbus-port", type=port_number, default=1502, help="Porta Modbus TCP local.")
    parser.add_argument("--session-ttl", type=session_ttl, default=DEFAULT_TTL, metavar="SECONDS",
                        help=f"Duração absoluta da sessão em segundos (padrão {DEFAULT_TTL}).")
    args = parser.parse_args()

    if args.http_port == args.modbus_port:
        parser.error("As portas HTTP e Modbus devem ser diferentes.")

    session = SessionManager(args.session_ttl)
    app = create_app(session=session, modbus_port=args.modbus_port)
    try:
        BridgeServer(app, session, args.http_port).run()
    except KeyboardInterrupt:
        # Uvicorn reapresenta SIGINT após concluir o shutdown.
        pass


if __name__ == "__main__":
    main()
