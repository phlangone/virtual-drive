# Product scope — v1.0 design baseline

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
TCP listens on a user-selected existing host address, default loopback; LAN access explicitly selected. Default port 502, configurable alternative. Up to four clients. Never change host IP, DHCP, gateway, routing, firewall or NIC settings. Virtual Ethernet configuration is metadata where retained, not a second network interface. No Internet exposure by default.

## Exclusions
PROFIBUS, PROFINET, EtherNet/IP, SoftPLC, PID, vector control, PWM, electrical switching, safety functions, detailed motor physics, web server, Wokwi integration and FPGA HIL are not v1 requirements.

## Acceptance
A physical ESP32 master can read, command and monitor the virtual drive over RS485; equivalent TCP client workflow uses the Ethernet command registers. Invalid writes return exceptions; source selections and I/O change actual behavior; communication interruption triggers configured watchdog; portable build runs on a clean Windows machine. Physical drive comparison is desirable, not claimed complete.

## References
WEG CFW500 Programming Manual V3.9X, 10006739493/09 (May 2024); Modbus RTU Manual 10001316347/03 (March 2022); Ethernet Manual 10003256298/03 (June 2025). Manuals are reference material, not redistributed under the project license.
