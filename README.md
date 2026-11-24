# VirtualDrive

Educational desktop emulator inspired by the WEG CFW500 frequency inverter. It exposes a functional subset of the drive's parameters over real Modbus RTU or TCP connections so students can develop and test embedded firmware, PLC logic and supervisory applications without a physical drive.

**Status:** design stage; no executable or protocol implementation has been released.

## Documentation
- [Product scope](docs/scope.md)
- [Parameter specification](docs/parameter-specification.md)
- [Behavioral model](docs/behavioral-model.md)
- [Software architecture](docs/architecture.md)

Planned: Windows portable release, English and Brazilian Portuguese UI, functional virtual I/O, fault injection and ESP32 examples. RTU and TCP are mutually exclusive.

## License
MIT. Third-party dependencies retain their respective licenses.

## Disclaimer
Independent educational project, not affiliated with or endorsed by WEG. CFW500 and WEG identify the reference product. The emulator is not a certified drive, safety system or replacement for validation on physical equipment. Numerical models are approximations.
