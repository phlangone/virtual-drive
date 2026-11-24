# Parameter specification

**Revision:** 0.1 · **Status:** Design baseline

Design baseline, not a verified firmware replica. References: Programming Manual V3.9X 10006739493/09 (quick reference and chapters 7, 14, 15, 18–20); RTU 10001316347/03 chapters 3, 5–7; Ethernet 10003256298/03 chapters 5, 6, 10. Programming manual governs core defaults; Ethernet manual governs Ethernet specifics. Resolve conflicts explicitly before implementing.

## Register contract

All supported parameters are 16-bit holding registers. The zero-based register address equals the parameter number.

### Supported functions

| Function code | Operation |
| --- | --- |
| 03 | Read Holding Registers |
| 06 | Write Single Register |
| 16 | Write Multiple Registers |
| 43 / MEI 14 | Read Device Identification |

FC01, FC02, FC04, FC05 and FC15 are excluded (SoftPLC).

### Exceptions

| Code | Condition |
| --- | --- |
| 01 | Unsupported function |
| 02 | Unmapped address |
| 03 | Invalid value or prohibited write |

Unsupported enumeration values must not be silently accepted. Validate all values of a multi-write before applying them; this is a proposed deterministic simulator policy whose real-device semantics remain to be verified.

### Encoding and access

Decode signed values as two's complement. For scaled numeric quantities:

$$
x_{\mathrm{engineering}}=\frac{x_{\mathrm{raw}}}{S}
$$

where $S$ is the scale factor. Enumerations, bitfields and normalized network words are exceptions.

| Access | Meaning |
| --- | --- |
| R | Read-only |
| W | Read/write |
| C | Configurable when stopped |
| N | Writable only by the appropriate network |

Defaults are expressed in engineering units unless noted. A dash denotes a computed value.

## Telemetry

| Parameter | Meaning | Access | Scale |
| --- | --- | --- | --- |
| `P0001` | Speed reference (fixed factory display scale) | R | 10 |
| `P0002` | Output speed (fixed factory display scale) | R | 10 |
| `P0003` | Motor current A | R | 10 |
| `P0004` | DC link V | R | 1 |
| `P0005` | Output frequency Hz | R | 10 |
| `P0006` | Drive state | R | enum |
| `P0007` | Output voltage V | R | 1 |
| `P0009` | Motor torque % | R | 10 signed |
| `P0010` | Output power kW | R | 10 |
| `P0011` | Power factor | R | 100 signed |
| `P0012` | DI state | R | bits |
| `P0013` | DO state | R | bits |
| `P0014` | AO1 % | R | 10 |
| `P0018` | AI1 % | R | 10 signed |
| `P0043` | Enabled time h | R | 10 |
| `P0044` | Output energy kWh | R | 1 |
| `P0048` | Current alarm | R | code |
| `P0049` | Current fault | R | code |
| `P0050` | Last fault | R | code |

P0006 implemented states: 0 Ready, 1 Run, 2 Undervoltage, 3 Fault, 5 Configuration. Other states outside scope. P0001/P0002 use fixed factory display scale: raw 600 at nominal frequency (P0403); P0208–P0210 are not implemented. Verify exact power semantics on hardware.

## Motion and motor

| Parameter | Meaning | Access | Default | Scale / range |
| --- | --- | --- | --- | --- |
| `P0100` | Acceleration | W | 10 s | 10; 0.1–999 s |
| `P0101` | Deceleration | W | 10 s | same |
| `P0102` | Second acceleration | W | 10 s | same |
| `P0103` | Second deceleration | W | 10 s | same |
| `P0105` | Ramp selection | W | 2 | 0 first, 1 second, 2 DI, 3 serial, 5 network |
| `P0121` | HMI reference | W | 3 Hz | 10; 0–500 Hz |
| `P0122` | JOG reference | W | 5 Hz | 10 signed; −500–500 Hz |
| `P0133` | Minimum speed | W | 3 Hz | 10; 0–500 Hz |
| `P0134` | Maximum speed | W | 66 Hz | 10; 0–500 Hz |
| `P0399` | Motor efficiency | C | 80% proposed | 10; 50.0–99.9% |
| `P0400` | Rated voltage | C | 220 V proposed | 1; 200–600 V |
| `P0401` | Rated current | C | 3.5 A proposed | 10; 0–400 A |
| `P0402` | Rated speed | C | 1720 rpm proposed | 1; 0–30000 rpm |
| `P0403` | Rated frequency | C | 60 Hz proposed | 1; 0–500 Hz |
| `P0404` | Rated power | C | 5 (0.75 kW) | WEG enum 0–27 |
| `P0407` | Rated power factor | C | 0.80 proposed | 100; 0.50–0.99 |

Motor values are representative, not universal factory settings; four poles fixed for initial model. Encoding follows the programming manual, pp. 0-14–0-15. Cross-parameter physical validity remains a model requirement.

## Command sources (C)

| Parameter | Factory | Supported option codes |
| --- | --- | --- |
| `P0220` LOC/REM | 2 | 0 fixed LOC; 1 fixed REM; 2/3 HMI initial LOC/REM; 4 DI; 5/6 serial initial LOC/REM; 9/10 Ethernet initial LOC/REM |
| `P0221` local reference | 0 | 0 HMI, 1 AI1, 9 serial, 11 Ethernet |
| `P0222` remote reference | 1 | same |
| `P0223` local direction | 2 | 0 forward, 1 reverse, 2/3 HMI, 4 DI, 5/6 serial, 9/10 Ethernet |
| `P0224` local run | 0 | 0 HMI, 1 DI, 2 serial, 4 Ethernet |
| `P0225` local JOG | 1 | 0 inactive, 1 HMI, 2 DI, 3 serial, 5 Ethernet |
| `P0226` remote direction | 4 | same as `P0223` |
| `P0227` remote run | 1 | same as `P0224` |
| `P0228` remote JOG | 2 | same as `P0225` |

### Network-ready presets

| Parameter | RTU Ready | TCP Ready |
| --- | ---: | ---: |
| `P0220` | 1 | 1 |
| `P0222` | 9 | 11 |
| `P0226` | 5 | 9 |
| `P0227` | 2 | 4 |
| `P0228` | 3 | 5 |
| `P0105` | 3 | 5 |

Local settings retain factory values. These are simulator presets, not factory resets.

## Virtual I/O

| Parameter | Meaning | Access | Default | Supported options |
| --- | --- | --- | --- | --- |
| `P0231` | AI1 function | C | 0 | 0 reference, 1 unused |
| `P0232` | AI1 gain | W | 1.000 | 0–9.999, scale 1000 |
| `P0233` | AI1 signal | C | 0 | 0 normal 0–10V/20mA, 1 4–20mA, 2 reversed zero-based, 3 20–4mA |
| `P0234` | AI1 offset % | W | 0 | ±100, scale 10 signed |
| `P0235` | AI1 filter | W | 0 s | 0–16, scale 100 |
| `P0251` | AO1 function | W | 2 | 0 reference, 1 unused, 2 actual speed, 5 current, 8 power, 11 torque, 18/19/20 network values |
| `P0252` | AO1 gain | W | 1.000 | 0–9.999, scale 1000 |
| `P0253` | AO1 signal | W | 0 | 0 0–10V, 1 0–20mA, 2 4–20mA, 3 10–0V, 4 20–0mA, 5 20–4mA |
| `P0263–266` | DI1–4 function | C | 1/8/20/10 | 0 unused, 1 run, 2 enable, 8 direction, 9 LOC/REM, 10 JOG, 14 second ramp, 20 reset |
| `P0275–276` | DO1–2 function | W | 13/2 | 0 unused, 2 frequency above Fx, 4 at reference, 10 remote, 11 run, 12 ready, 13 no fault, 20 `P0695`, 21 forward, 26 fault, 35 no alarm, 36 no fault/alarm, 52 reverse |
| `P0287` | Fx hysteresis | W | 0.5 Hz | 0–10, scale 10 |
| `P0288` | Fx threshold | W | 3 Hz | 0–500, scale 10 |
| `P0695` | Network DO word | N | 0 | 0–31, bits 0–1 connected |
| `P0696–698` | Network AO values | N | 0 | signed 16-bit, 32767 = 100% |

AO1 function is P0251 (P0254 is AO2); Ethernet manual example contains inconsistent AO numbering. Use programming manual. Confirm analog gain/offset ordering, reference normalization and exact DO hysteresis before implementing. DI UI represents logical inputs, not NPN/PNP wiring.

## Network and diagnostics

| Parameter | Meaning | Access | Default / values |
| --- | --- | --- | --- |
| `P0308` | RTU address | C | 1; 1–247 |
| `P0310` | Baud | C | 1; 0=9600,1=19200,2=38400 |
| `P0311` | Serial format | C | 1; 0=8N1,1=8E1,2=8O1,3=8N2,4=8E2,5=8O2 |
| `P0312` | Serial protocol | C | 2=RTU serial 1; only supported RTU option |
| `P0313` | Communication error action | C | 1; 0–5 |
| `P0314` | Serial watchdog | C | 0.0 s; 0–999 s, scale 10 |
| `P0316` | Serial state | R | 0 inactive,1 active,2 watchdog error |
| `P0680` | Status word | R | computed |
| `P0681` | Actual speed normalized | R | signed 16-bit |
| `P0682` | Serial control | N RTU | 0 |
| `P0683` | Serial reference | N RTU | 0 |
| `P0684` | Ethernet control | N TCP | initial 0 (simulator assumption) |
| `P0685` | Ethernet reference | N TCP | initial 0 (simulator assumption) |
| `P0800` | Ethernet ID | R | 1 TCP active profile, otherwise 0 |
| `P0801` | Ethernet state | R | 0 setup,1 init,2 wait,3 idle,4 active,5 error,7 exception,8 access error |
| `P0803` | Ethernet rate | C | 0 auto; metadata only |
| `P0806` | TCP timeout | C | 0 disabled; provisional 0–65.5 s, scale 10 |
| `P0810` | IP mode | C | 1 DHCP; 0 static; metadata |
| `P0811–814` | IP octets | C | 192/168/0/14; metadata |
| `P0815` | CIDR | C | 24; 1–31; metadata |
| `P0816–819` | Gateway octets | C | 0/0/0/0; metadata |
| `P0849` | Apply Ethernet config | C | 0 normal,1 apply/reinitialize simulated Ethernet; auto return 0 |

Actual bind address/port are application settings, not WEG registers. No host network changes. Inactive transport words are readable for diagnostics but not writable from wrong interface. Serial settings apply after response or explicit restart; confirm real device apply timing. RTU manual p.11 conflicts with p.13–14 on P0312; use option 2 per detailed table. 

### Control word (P0682 / P0684)

| Bit | Function |
| ---: | --- |
| 0 | Run |
| 1 | General enable |
| 2 | Direction |
| 3 | JOG |
| 4 | Remote |
| 5 | Second ramp |
| 6 | Quick stop |
| 7 | Fault reset |
| 8–15 | Reserved |

### Status word (P0680)

| Bit | Function |
| ---: | --- |
| 0 | STO |
| 1 | Run command |
| 2 | Fire Mode (newer Ethernet manual) |
| 3 | Reserved |
| 4 | Quick stop |
| 5 | Second ramp |
| 6 | Configuration |
| 7 | Alarm |
| 8 | Run / ramp active |
| 9 | General enable |
| 10 | Forward |
| 11 | JOG |
| 12 | Remote |
| 13 | Undervoltage |
| 14 | Automatic PID |
| 15 | Fault |

Unsupported feature bits remain zero.

### Normalized speed words

For reference and feedback, the signed raw value $r=8192$ corresponds to the motor nominal frequency $f_n$ (P0403).

$$
f=\frac{r}{8192}f_n,\qquad -32768\leq r\leq32767
$$

The direction of the reference is the sign of the reference multiplied by $+1$ when control bit 2 is set, or $-1$ otherwise.

## Remaining verification gates

- [x] P0314 default, range and scale (RTU manual p. 15).
- [ ] Confirm P0806 unit/range on hardware; provisional 0.1 s resolution and 0–65.5 range from programming manual.
- [x] P0001/P0002 fixed factory display scale (programming manual 5-5 and 19-1).
- [x] Motor parameter encodings (programming manual pp. 0-14–0-15).
- [ ] Ramp base and AO normalization.
- [ ] Reset edge behavior and factory-profile dependencies.
- [ ] Protocol identity fields and exact RTU/TCP exception behavior.

Verify against the manuals and physical tests where available. Do not mark pending fields implemented until verified. This document defines a supported subset, not all WEG parameters. At milestone 02, P0001, P0002 and P0806 are exposed with the limitations above. See the [development guide](development.md).

---

[Project overview](../README.md) · [Product scope](scope.md) · [Parameter specification](parameter-specification.md) · [Behavioral model](behavioral-model.md) · [Architecture](architecture.md)
