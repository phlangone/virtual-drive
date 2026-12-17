"""Executar o Bridge localmente em processo próprio."""

import argparse
import sys

from .api import create_app
from .service import BridgeServer as ServiceServer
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


class BridgeServer(ServiceServer):
    """Apresentar as credenciais no terminal da CLI."""

    def __init__(self, app, session, port, *, tunnel=None):
        super().__init__(app, session, port, tunnel=tunnel, announce=self._print_credentials,
                         tunnel_failed=self._print_failure, tunnel_progress=self._print_progress)

    @staticmethod
    def _print_credentials(url, token):
        if url:
            print(f"URL HTTPS com acesso inicial confirmado: {url}", flush=True)
        audience = "autorizado" if url else "local"
        print(f"Token da sessão (copie para o cliente {audience}): {token}", flush=True)

    @staticmethod
    def _print_progress(progress):
        if progress.stage == "requesting":
            print(f"Solicitando Quick Tunnel ({progress.attempt}/{progress.total_attempts})…",
                  file=sys.stderr, flush=True)

    @staticmethod
    def _print_failure(reason):
        print(f"Quick Tunnel: {reason}", file=sys.stderr, flush=True)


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
