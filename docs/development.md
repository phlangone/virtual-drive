# Development guide

**Milestone:** 01 — Parameter infrastructure

This is a source-code foundation, not yet a working drive or Modbus server.

## Local setup

Python 3.11 or newer is required. On Windows, from the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
```

No GUI or communication dependencies are needed at this stage.

## Structure

| Module | Responsibility |
| --- | --- |
| `core/parameters.py` | Immutable parameter definition, validation and wire encoding |
| `core/store.py` | Sparse register storage, permissions and atomic writes |
| `devices/cfw500/catalog.py` | Representative catalog, bilingual labels, source references |
| `devices/cfw500/presets.py` | Factory and network-ready profiles |
| `tests/test_parameters.py` | Unit tests of the infrastructure |

The catalog is the implementation source of truth. The specification remains the design baseline. Register defaults for telemetry are initial placeholders, not simulated output.

## Interactive example

```python
from virtualdrive.core.parameters import Source
from virtualdrive.devices.cfw500.presets import Preset, new_store

store = new_store(Preset.RTU_READY)
store.write_raw(682, [0x0017, 4096], source=Source.RTU, stopped=True)
print(store.read_raw(682, 2))  # [23, 4096]
```

This only stores the command and reference. The next milestone implements the drive response.

## Verification notes

- P0314: RTU manual p. 15 gives 0.0–999.0 s, default zero, configuration-only. Raw resolution is 0.1 s.
- P0404: programming manual p. 0-15 gives code 5 for 0.75 kW. Motor data are representative.
- P0001, P0002 and P0806 remain excluded from the live catalog pending verification. Requests for them return an unmapped-address error.
- Ethernet IP, gateway and link-rate parameters are metadata only; no OS network modification.
- P0849 stores the request but does not yet trigger Ethernet lifecycle behavior.
- No motion, physical I/O, watchdog, fault behavior, Modbus transport or GUI is implemented in milestone 01. Cross-parameter constraints and model validity belong to the next milestone.

[Project overview](../README.md) · [Parameter specification](parameter-specification.md)
