# Software architecture

**Revision:** 0.2 · **Status:** Implementation baseline through milestone 05

## Stack and constraints

| Layer | Technology |
| --- | --- |
| Language | Python 3 (version pinned at implementation) |
| Desktop UI | PySide6 / Qt Widgets |
| Modbus RTU/TCP | PyModbus server |
| Serial port enumeration | PySerial |
| Testing | pytest |
| Packaging | PyInstaller portable Windows directory |
| CI/CD | GitHub Actions |
| Localization | Qt translation resources (en-US and pt-BR) |

Pin compatible dependencies after the proof of concept. Avoid undocumented library internals and do not rewrite protocol stacks.

MIT source license; check Qt/PySide LGPL/commercial terms and distribution notices before release.

## Proposed layout

```text
src/virtualdrive/
  core/             # parameter store, clock, interfaces
  devices/cfw500/   # catalog, drive, motor, routing, io, faults
  protocols/        # RTU/TCP adapters, request validation, diagnostics
  controller.py     # application session and immutable snapshots
  ui/               # Qt windows, views, bilingual labels and themes
  app.py            # composition root
tests/            # unit, wire, controller and offscreen GUI tests
examples/esp32/
docs/
.github/workflows/
```

## Components and ownership

```mermaid
flowchart TD
    UI["Desktop UI"] --> Controller["ApplicationController"]
    Controller --> Store["ParameterStore"]
    Controller --> Drive["DriveModel"]
    Controller --> Transport["Active TransportAdapter"]
    Transport --> Store
    Drive --> Store
    Drive --> IO["VirtualIO"]
    Drive --> Faults["FaultManager / Watchdog"]
    Transport --> RTU["Modbus RTU"]
    Transport --> TCP["Modbus TCP"]
```

RTU and TCP are alternative adapters; only one is active at a time.

### `ParameterDefinition`

address, label keys, raw type, engineering scale, min/max, enum subset, default, access flags, source restrictions, applicability, reference citation. Machine-readable catalog is authoritative; generate parameter table/UI metadata from it. Do not duplicate definitions.

### `ParameterStore`

`read_raw(address,count,source)`, `write_raw(address,values,source)`, `read_engineering`, `write_engineering`; validate range, sparse map, permissions and state; atomic batch validation. Raise typed errors translated to Modbus exceptions. UI cannot write network-only values except explicit simulation/test facilities that do not impersonate HMI.

### `DriveModel`

`tick(dt)`, command-source resolution, state transitions, ramp/feedback and motor calculations. No Qt, serial or socket imports.

### `VirtualIO`

input setters, function routing, output snapshots; FaultManager and Watchdog maintain independent cause/state and communicate with model.

### `TransportAdapter`

`start(config)`, `stop()`, status, request handling; exactly one active adapter; shared ParameterStore; record RX/TX and accepted valid telegrams. RTU serial settings from parameters; TCP bind address and port from host settings. TCP cap four active clients, implemented using the pinned PyModbus connection hook. FC43 identification clearly denotes independent emulator; verify identity fields against reference.

### `ApplicationController`

owns lifecycle, exclusive transport selection, presets, simulation inputs, settings and immutable snapshots. Changing mode stops old server before new `start`; handle bind/serial errors and clean shutdown.

### `UI`

parameter table with raw/engineering values, source/permission indicators, monitor, virtual terminals, simulation/fault controls, communication settings and bounded timestamped logs. Qt main thread only for widgets. No direct socket or model mutation from UI.


## Concurrency

Use a single owner event loop in a worker thread for model and protocol tasks; queue UI commands to owner; publish immutable snapshots via Qt signals. Serialize register transactions and ticks; use monotonic clock. Never block GUI on server I/O. PyModbus integration must demonstrate custom validation and sparse addressing, valid-frame watchdog, exception mapping and trace hooks before UI development. Avoid polling shared mutable state across threads.

## Persistence

Qt QSettings stores user interface preferences, window geometry and host connection choices. Persistent drive parameter configurations remain deferred; runtime telemetry/faults are not persisted. Factory reset restores documented defaults plus representative profile; Ready presets are explicit overrides. Never alter host network settings. Default TCP loopback, user chooses LAN IP or all interfaces with warning; no automatic firewall changes.

## Delivery milestones

1. Catalog verification and model unit tests; CLI/headless model harness.
2. RTU proof of concept, loopback or paired serial ports and physical ESP32 acceptance; exact address and exception checks.
3. TCP adapter, multi-client testing and mutual exclusion.
4. Functional UI, terminals, fault injection, translations, persistence.
5. Portable build on clean Windows, docs, examples and release checklist.

## Acceptance / CI

| Test layer | Coverage |
| --- | --- |
| Unit | No GUI or physical hardware required |
| Integration | Local TCP and virtual serial pairs where available |
| Hardware | Physical tests documented separately |
| Protocol | FC03/06/16/43, zero-based addressing, signed payloads, read-only and invalid writes, unsupported addresses/functions, multi-write behavior |
| Lifecycle | Watchdog recovery, four clients, mode switching, port conflicts, clean shutdown |
| UI | Responsiveness, language switching, persistence |
| Packaging | Smoke test without installed Python or Qt |

No certification or physical-equivalence claims.

## Open decisions

PyModbus 3.11.4, PySerial 3.5 and optional PySide6 6.8.3 are pinned. Serial changes require adapter restart; FC43 identifies the independent emulator. TCP Unit Identifier behavior, P0806 scale and model calibration remain hardware verification gates; see parameter specification. Documentation is English; UI bilingual as approved. Future web/Wokwi adapters can reuse core but are not required now.

---

[Project overview](../README.md) · [Product scope](scope.md) · [Parameter specification](parameter-specification.md) · [Behavioral model](behavioral-model.md) · [Architecture](architecture.md)
