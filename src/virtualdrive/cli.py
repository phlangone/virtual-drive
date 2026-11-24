"""Temporary headless laboratory entry point, before the desktop UI."""
import argparse
import asyncio
import sys

from virtualdrive.devices.cfw500.drive import DriveModel
from virtualdrive.devices.cfw500.presets import Preset
from virtualdrive.protocols.rtu import BAUD_RATES, RtuAdapter, available_ports

FORMATS = ("8N1", "8E1", "8O1", "8N2", "8E2", "8O2")


async def serve(args):
    drive = DriveModel(Preset.RTU_READY)
    drive.write_engineering(308, args.address)
    drive.write_engineering(310, BAUD_RATES.index(args.baud))
    drive.write_engineering(311, FORMATS.index(args.format))
    drive.write_engineering(314, args.watchdog)
    drive.set_load(args.load / 100)
    adapter = RtuAdapter(drive, args.port, handle_local_echo=args.local_echo)
    await adapter.start()
    print(f"RTU server: {args.port}, address {args.address}, {args.baud} {args.format}")
    print("Press Ctrl+C to stop.", flush=True)
    try:
        while True:
            await asyncio.sleep(1)
            print(f"{drive.frequency:6.1f} Hz | {drive.motor.rpm:6.0f} rpm | "
                  f"{drive.motor.current:5.2f} A | "
                  f"P0680=0x{drive.store.read_raw(680)[0]:04X} | "
                  f"A{drive.alarm:04d} F{drive.fault:04d}", flush=True)
            if args.trace:
                while adapter.traces:
                    entry = adapter.traces.popleft()
                    print("TX" if entry.sending else "RX", entry.data.hex(" ").upper())
            if adapter.restart_required:
                print("Serial configuration changed; restart required.")
    finally:
        await adapter.stop()


def main():
    parser = argparse.ArgumentParser(description="VirtualDrive Modbus RTU lab")
    parser.add_argument("--list-ports", action="store_true")
    parser.add_argument("--port")
    parser.add_argument("--address", type=int, default=1, choices=range(1, 248), metavar="1..247")
    parser.add_argument("--baud", type=int, default=19200, choices=BAUD_RATES)
    parser.add_argument("--format", default="8E1", choices=FORMATS)
    parser.add_argument("--watchdog", type=float, default=0)
    parser.add_argument("--load", type=float, default=50)
    parser.add_argument("--trace", action="store_true")
    parser.add_argument("--local-echo", action="store_true")
    args = parser.parse_args()
    if args.list_ports:
        print("\n".join(available_ports()) or "No serial ports found.")
        return 0
    if not args.port:
        parser.error("--port is required (or use --list-ports)")
    try:
        asyncio.run(serve(args))
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"VirtualDrive: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
