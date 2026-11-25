# Desktop interface

**Milestone:** 05 — Virtual bench

Install and run the desktop UI (Python 3.11 or newer):

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev,gui]"
.\.venv\Scripts\python.exe -m virtualdrive.app
```

The existing `virtualdrive` CLI remains unchanged; `virtualdrive-gui` is an additional entry point. PySide6 6.8.3 is pinned as an optional GUI dependency.

## Workspace

A compact desktop bench with a stylized, functional CFW500-inspired HMI, live motor measurements, configurable 5/10/30/60/120-second trend, virtual terminals and fault controls. Start/stop/pause server controls use the configuration from Communication. The HMI only enables commands permitted by the active parameter configuration; it does not override network control.

The trend uses signed frequency/reference on the left axis and current on the right axis. Automatic frequency scaling adds at least 15% headroom above positive peaks and below negative peaks (minimum 1 Hz), with rounded grid ticks. Its bounded history is sampled approximately every 100 ms. The model remains deterministic and continues to run at approximately 20 ms integration steps.

Terminal labels in the workspace remain neutral (DI1–DI4, DO1–DO2, AI1, AO1). Hover over a terminal to see its currently configured function and parameter number; the visible label is independent of the selected preset.

## Other pages

- **Parameters:** all catalog entries, group/search filter, engineering value and raw word, access, supported enum choices, ranges and manual references. Explicit edits go through the owner loop and are rejected if not permitted.
- **Communication:** RTU port/address/baud/format or TCP bind address/port/unit ID. Serial settings are applied when starting the server; a parameter change may require restart. Selecting a protocol does not change drive command sources. Apply RTU/TCP Ready in Settings or configure sources manually. Network exposure requires explicit confirmation.
- **Diagnostics:** bounded RX/TX byte trace, bit-level control/status words and session alarm/fault history. Trace entries are raw chunks, not decoded frames. The event history samples state transitions, not an exhaustive device fault log.
- **Settings:** live Portuguese (Brazil)/English switching, light/dark palettes, Factory/I/O Ready/RTU Ready/TCP Ready presets. Presets replace drive configuration after confirmation when server and motor are stopped.

### I/O Ready

Fixed remote mode; no Modbus server required. DI1 run/stop, DI2 direction (ON forward, OFF reverse), DI3 fault reset, DI4 JOG, AI1 0–10 V speed reference (0 V = P0133; 10 V = P0134), AO1 0–10 V absolute output-frequency feedback relative to P0134. DO1 indicates no fault and DO2 frequency above Fx (P0288, with hysteresis). All inputs begin inactive. The HMI displays telemetry but does not override configured terminal commands. First ramp selected. This is an educational preset, not a claimed WEG factory profile.

Preferences, window geometry and host connection choices persist via Qt QSettings. Drive parameters and simulation telemetry remain session-local; persistent drive configurations/import-export and exhaustive protocol decoding are deferred. Parameter names and supported enum labels are bilingual; original manual notes and low-level exceptions may remain in English.

## Concurrency

Qt owns widgets on the main thread. A dedicated asyncio owner thread runs Session, DriveModel, transport adapters and the idle clock. Qt queued signals carry immutable snapshots; commands are queued to the owner, with no direct widget mutation of the store. Shutdown waits asynchronously for the owner to close active transport. No network configuration is modified.

## Validation

CI installs GUI extras and runs the existing protocol/model tests, session integration tests and Qt smoke tests with the offscreen platform on Windows and Ubuntu. Offscreen tests check navigation, actions, theme, language and thread shutdown; visual acceptance on a real 1366×768 display, accessibility, hardware testing and release packaging remain pending.

[Architecture](architecture.md) · [Development guide](development.md)
