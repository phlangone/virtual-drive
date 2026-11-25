# VirtualDrive

Educational desktop emulator inspired by the WEG CFW500 frequency inverter. It exposes a functional subset of the drive's parameters over real Modbus RTU or TCP connections so students can develop and test embedded firmware, PLC logic and supervisory applications without a physical drive.

> [!NOTE]
> **Development status:** Milestone 06: desktop and communication CI passed; portable Windows beta pipeline under validation. Physical validation pending.

## Capabilities and roadmap

- Modbus RTU over USB–RS485 or Modbus TCP over the host network (one active at a time).
- Functional virtual I/O and fault injection.
- Portable Windows release.
- English and Brazilian Portuguese interface.
- ESP32 integration examples.

## Download and feedback

- [Releases](https://github.com/phlangone/virtual-drive/releases): Windows x64 ZIP and SHA-256 when a release is published.
- [Report a bug or suggest an improvement](https://github.com/phlangone/virtual-drive/issues/new/choose).
- [Release process](docs/release-process.md): versioning, CI/CD, testing and feedback triage.

## Documentation

| Document | Contents |
| --- | --- |
| [Product scope](docs/scope.md) | Requirements, boundaries and acceptance criteria |
| [Parameter specification](docs/parameter-specification.md) | Register map, defaults, access rules and scaling |
| [Behavioral model](docs/behavioral-model.md) | Motor equations, drive states, I/O and faults |
| [Software architecture](docs/architecture.md) | Components, concurrency, testing and packaging |
| [Modbus RTU laboratory](docs/rtu-lab.md) | Serial server and physical test procedure |
| [Modbus TCP transport](docs/tcp-transport.md) | TCP configuration, lifecycle and verification |
| [Desktop interface](docs/desktop-ui.md) | Virtual bench, preferences and GUI architecture |
| [Release process](docs/release-process.md) | Versioning, CI/CD and feedback |
| [Development guide](docs/development.md) | Local setup, tests and current implementation status |

## License
[MIT](LICENSE). Third-party dependencies retain their respective licenses.

## Disclaimer

Independent educational project, not affiliated with or endorsed by WEG. CFW500 and WEG identify the reference product. The emulator is not a certified drive, safety system or replacement for validation on physical equipment. Numerical models are approximations.
