# Modbus TCP transport

**Milestone:** 04 — Headless TCP server

The TCP adapter uses the same parameter store and behavioral model as RTU. It does not create a second register map or change host network settings.

## Configuration

| Setting | Default | Meaning |
| --- | --- | --- |
| Bind address | 127.0.0.1 | Loopback only; choose an existing host IPv4 address for LAN access |
| Port | 502 | Standard Modbus TCP port; configurable (e.g. 1502) |
| Unit Identifier | 1 | Single configurable unit, 0–255; simulator policy, not confirmed WEG behavior |
| Concurrent clients | 4 | Additional connections closed immediately |
| Watchdog | Disabled | P0806, provisional 0.1 s resolution |

Do not expose this unauthenticated protocol to the Internet. P0810–P0819 are virtual configuration metadata; never modify the PC address, routes, firewall or DHCP. P0849 resets virtual commands and communication state, not the host listener.

## Headless verification

From the repository root, with the editable package installed:

```powershell
.\.venv\Scripts\python.exe -m virtualdrive.cli --mode tcp --tcp-port 1502 --trace
```

Port 1502 is convenient for an unprivileged local test. For a client on the same PC use 127.0.0.1, port 1502, unit ID 1. For an external client explicitly select an existing LAN IP with `--host`; the default is not externally reachable.

| Parameter | Operation | Value |
| --- | --- | --- |
| P0100 | FC06 | 50 (5.0 s) |
| P0684/P0685 | FC16 | [23, 4096] (forward run, 30 Hz) |
| P0680/P0681 | FC03 | State and signed normalized speed |
| P0005 | FC03 | Frequency, scale 10 |
| P0684 | FC06 | 22 (ramp stop) |

RTU uses P0682/P0683; TCP uses P0684/P0685. Writes from the inactive transport are rejected. FC03, FC06, FC16 and FC43/MEI 14 use the shared bridge. The server accepts a single configured unit ID; nonmatching requests are ignored. Broadcast writes are disabled.

## Lifecycle and diagnostics

Both adapters share a single owner-loop runtime, model tick, bounded byte trace, pause/resume and ownership guard. Stop the active adapter before opening another. The TCP adapter exposes a client count and a method to disconnect all current clients without closing the listener. Pause discards requests without refreshing the watchdog.

The four-client limit uses the connection factory hook of pinned PyModbus 3.11.4. This is a version-specific integration point covered by wire tests; revalidate when upgrading. Modbus framing and encoding remain PyModbus responsibilities.

## Verification boundaries

The test suite covers TCP MBAP requests on Windows and Linux, identity, exceptions, client admission/reuse, shared data, watchdog and adapter exclusivity. Actual LAN hardware and the CFW500 Unit Identifier semantics are not yet validated. USB-direct/RS485/Wi-Fi firmware laboratories will be developed separately.

[Development guide](development.md) · [Architecture](architecture.md)
