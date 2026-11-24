# Development guide

**Milestone:** 03 — Modbus RTU

The headless drive responds to parameter commands and explicit simulation ticks. A headless Modbus RTU server is available; TCP and desktop UI are not implemented yet.

## Local setup

Python 3.11 or newer is required. On Windows, from the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
```

PyModbus and PySerial are installed by the project; no GUI dependencies yet.

## Structure

| Module | Responsibility |
| --- | --- |
| `core/parameters.py` | Immutable parameter definition, validation and wire encoding |
| `core/store.py` | Sparse register storage, permissions and atomic writes |
| `devices/cfw500/catalog.py` | Representative catalog, bilingual labels, source references |
| `devices/cfw500/presets.py` | Factory and network-ready profiles |
| `devices/cfw500/drive.py` | State, source routing, ramps, watchdog and telemetry publication |
| `devices/cfw500/motor.py` | Scalar V/f motor approximation |
| `devices/cfw500/io.py` | Logical terminals and analog conditioning |
| `tests/test_parameters.py` | Parameter infrastructure tests |
| `tests/test_drive.py` | Headless behavioral acceptance tests |

The catalog is the implementation source of truth. The specification remains the design baseline. Register defaults are initial placeholders; DriveModel publishes actual simulated values on every tick.

## Headless demo

```powershell
.\.venv\Scripts\python.exe examples/headless_demo.py
```

The demo writes the RTU control and speed reference, advances the virtual clock at 20 ms intervals, prints telemetry and stops by ramp. It does not open a serial port.

```python
from virtualdrive.core.parameters import Source
from virtualdrive.devices.cfw500.drive import DriveModel
from virtualdrive.devices.cfw500.presets import Preset

drive = DriveModel(Preset.RTU_READY)
drive.write_raw(682, [0x0017, 4096], source=Source.RTU)
for _ in range(250):
    drive.tick(0.02)
print(drive.store.read_raw(681))  # expected [4096]
```

## Verification notes

- P0314: RTU manual p. 15 gives 0.0–999.0 s, default zero, configuration-only. Raw resolution is 0.1 s.
- P0404: programming manual p. 0-15 gives code 5 for 0.75 kW. Motor data are representative.
- P0001/P0002 now use the fixed factory display scale (600 at P0403 Hz, one decimal; P0208–P0210 are not editable). See programming manual 5-5 and 19-1.
- P0806 uses the programming manual range 0.0–65.5 and a provisional resolution of 0.1 s. The Ethernet manual differs in range notation; confirm on hardware.
- Ethernet IP, gateway and link-rate parameters are metadata only; no OS network modification.
- P0849 clears virtual TCP communication state and commands on a tick; real interface restart is deferred to the transport adapter.
- Source routing, ramps, I/O, fault latching and watchdog logic are implemented in the headless model. Only an explicit valid-telegram notification arms/refreshes the watchdog; adapters will provide it.
- RTU/TCP exclusivity is enforced by DriveModel; use its write methods rather than writing directly to its internal store.
- Remaining simplifications: quick stop uses the normal deceleration ramp, no separate shaft coast model, supply voltage changes DC-link telemetry but does not generate automatic protection events, fixed 4-pole model, and AO current/power scales use representative motor ratings as proxies for P0295/P0296. No automatic electrical protection curves.
- Milestone 02 CI passed (Windows and Linux workflow matrix). Milestone 03 validation is pending.
- See the [Modbus RTU laboratory](rtu-lab.md) for serial startup, wire tests and physical integration.

[Project overview](../README.md) · [Parameter specification](parameter-specification.md)
