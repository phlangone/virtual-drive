# Modbus RTU laboratory

**Milestone:** 03 — Serial server, pending hardware validation.

## Setup

From the repository root, install the project (Python 3.11 or newer):

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m virtualdrive.cli --list-ports
```

Start the server with a USB–RS485 adapter attached (replace COM3 with your port):

```powershell
.\.venv\Scripts\python.exe -m virtualdrive.cli --port COM3 --trace
```

Default configuration: address 1, 19200 baud, 8E1, watchdog disabled, mechanical load 50%. The RTU Ready preset selects remote serial control. Use `--help` for other settings. The terminal prints drive telemetry once per second. Ctrl+C closes the port.

## Physical connections

```mermaid
flowchart LR
    PC["PC / VirtualDrive"] --- USB["USB–RS485"]
    USB --- BUS["RS485 A/B + reference"]
    BUS --- TRX["3.3 V-compatible RS485 transceiver"]
    TRX --- ESP["ESP32 master"]
```

Use a converter with automatic direction control on the PC and a suitable 3.3 V transceiver on the ESP32. Match the differential pair according to the manufacturers' labels, which are not universally consistent, and use a signal reference as required by the hardware. Terminate the line at its ends when appropriate. Do not connect RS485 A/B directly to microcontroller GPIO. Configure the ESP32 UART and DE/RE timing to match the server. Start with a short point-to-point bus, one master and one server.

## First laboratory

All addresses below are **zero-based PDU addresses**, not 40001-style display numbers.

| Step | Function | Address | Data / expected result |
| ---: | --- | ---: | --- |
| 1 | FC03 | 100 | Read 1 register; initial 100 = 10.0 s |
| 2 | FC06 | 100 | Write 50 = 5.0 s |
| 3 | FC16 | 682 | Write [23, 4096] = run forward, enabled, 30 Hz reference |
| 4 | FC03 | 680 | Read 2 registers: state word and normalized speed |
| 5 | FC03 | 5 | Read 1 register; frequency rises toward 300 = 30.0 Hz |
| 6 | FC03 | 3 | Read 1 register; simulated motor current, scale 10 |
| 7 | FC06 | 682 | Write 22 = stop by ramp |
| 8 | FC03 | 5 | Wait for zero frequency |

Optional: configure `--watchdog 2`, start the drive, poll periodically, then stop sending requests for more than two seconds. The simulated drive should signal A0128 and stop by ramp under P0313 = 1.

## Protocol implementation

PyModbus 3.11.4 implements framing, CRC, serial transport, and standard request/response PDUs. PySerial 3.5 handles port access and enumeration. No custom Modbus stack is implemented. The model and request handlers share a single asyncio event loop; a 20 ms tick updates simulated telemetry. The custom context uses exact zero-based addresses and maps parameter errors to Modbus exceptions.

FC03, FC06, FC16 and FC43/MEI 14 are enabled. FC43 identifies the independent emulator, not a genuine WEG device. Other decoded services are rejected with exception 01. Unknown or undecodable RTU frames may be silently discarded by the pinned framer. Broadcast address zero and nonmatching addresses receive no response; broadcast writes are deliberately excluded from this first laboratory. Bad CRCs are handled by PyModbus. Serial settings written while the server is open are stored but take effect only after restarting the adapter; the temporary CLI does not persist them across process restarts. Pause/resume is available in the adapter API and will be exposed in the GUI. Packet traces are bounded diagnostic byte streams, not guaranteed one entry per frame.

## Validation

- Cross-platform PDU tests exercise reads, writes, exceptions, permissions, addressing and watchdog refresh.
- Linux pseudo-terminal test exercises actual serial framing, response suppression and wrong-address handling.
- Windows pseudo-terminal test is skipped; real Windows USB–RS485 and ESP32 validation remain pending.
- PyModbus documents limitations for multi-device shared RS485 buses; this milestone targets a single server and master. No deterministic timing or certification is claimed.

References: WEG Modbus RTU manual 10001316347/03, sections 3, 5–7; [PyModbus 3.11.4 documentation](https://pymodbus.readthedocs.io/en/v3.11.4/).

[Development guide](development.md) · [Parameter specification](parameter-specification.md)
