# Product scope

**Target release:** v1.0 · **Status:** Design baseline

## Objective

Provide an easy-to-download educational slave/server emulator for the CFW500, prioritizing network integration rather than electrical fidelity. A representative drive and I/O configuration is sufficient; no commercial part number or exact plug-in hardware is required.

## Required capabilities

- Modbus RTU over host serial port and USB–RS485 adapter; Modbus TCP over host IP network. Only one transport active at a time. No custom protocol stack.
- Read/write supported parameters at documented zero-based holding-register addresses; enforce access rules, ranges, scaling and source selection.
- Start/stop, general enable, direction, JOG, first/second ramp, limits, local/remote, fault reset; quick stop subject to supported V/f semantics.
- Representative 1 cv induction motor; deterministic simplified electrical/mechanical telemetry, adjustable load, accumulated energy and operating time.
- Four DI, two DO, one AI and one AO; functional configurable routing, not decorative indicators.
- Manual fault/alarm injection, real response interruption and automatic communication watchdog; independent diagnostics.
- Factory Default profile (documented defaults plus representative motor data), RTU Ready and TCP Ready profiles (explicit overrides).
- Desktop parameter editor, monitoring, virtual terminals, configuration and RX/TX log. English (en-US) and Brazilian Portuguese (pt-BR).
- Portable Windows distribution with bundled runtime; no Python/Qt installation expected. Serial adapter driver may be required. Linux/macOS later.
- Automated tests and ESP32 integration examples. MIT project license; dependency license compliance required.

## Network policy

| Setting | Requirement |
| --- | --- |
| Default bind address | Loopback; LAN access explicitly selected |
| TCP port | 502 by default; configurable alternative |
| Concurrent TCP clients | Up to four |
| Virtual Ethernet settings | Metadata where retained; not a second interface |
| Internet exposure | Disabled by default |

> [!IMPORTANT]
> Never change host IP, DHCP, gateway, routing, firewall or NIC settings.

## Exclusions

PROFIBUS, PROFINET, EtherNet/IP, SoftPLC, PID, vector control, PWM, electrical switching, safety functions, detailed motor physics, web server, Wokwi integration and FPGA HIL are not v1 requirements.

## Acceptance

- [ ] A physical ESP32 master can read, command and monitor the drive over RS485.
- [ ] The equivalent TCP workflow uses the Ethernet command registers.
- [ ] Invalid writes return appropriate exceptions.
- [ ] Source selections and virtual I/O change actual drive behavior.
- [ ] Communication interruption triggers the configured watchdog.
- [ ] The portable build runs on a clean Windows machine.

Physical drive comparison is desirable; it has not been completed.

## References

| WEG manual | Document | Date |
| --- | --- | --- |
| CFW500 Programming Manual V3.9X | 10006739493/09 | May 2024 |
| Modbus RTU | 10001316347/03 | March 2022 |
| Ethernet | 10003256298/03 | June 2025 |

Manuals are reference material and are not redistributed under the project license.

---

[Project overview](../README.md) · [Product scope](scope.md) · [Parameter specification](parameter-specification.md) · [Behavioral model](behavioral-model.md) · [Architecture](architecture.md)
