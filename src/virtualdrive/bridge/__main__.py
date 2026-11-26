"""Executar o Bridge localmente em processo próprio."""

import argparse
from secrets import token_urlsafe

import uvicorn

from .api import create_app
from .security import LOOPBACK


def port_number(value):
    port = int(value)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("A porta deve estar entre 1 e 65535.")
    return port


def main():
    parser = argparse.ArgumentParser(description="Bridge HTTP local do VirtualDrive.")
    parser.add_argument("--http-port", type=port_number, default=8080, help="Porta HTTP local.")
    parser.add_argument("--modbus-port", type=port_number, default=1502, help="Porta Modbus TCP local.")
    args = parser.parse_args()

    if args.http_port == args.modbus_port:
        parser.error("As portas HTTP e Modbus devem ser diferentes.")

    token = token_urlsafe(32)
    app = create_app(token=token, modbus_port=args.modbus_port)
    print(f"Token da sessão (copie para o cliente local): {token}", flush=True)
    uvicorn.run(
        app, host=LOOPBACK, port=args.http_port, workers=1, http="h11", ws="none",
        proxy_headers=False, access_log=False, log_level="warning",
    )


if __name__ == "__main__":
    main()
