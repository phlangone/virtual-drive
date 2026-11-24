# Behavioral model

**Revision:** 0.2 · **Status:** Headless implementation; validation pending

This document describes the simplified, deterministic model used for network integration tests. It is not a verified reproduction of the CFW500 firmware or a high-fidelity electrical simulation.

## 1. State and time

A single drive instance maintains independent HMI, digital-input, serial and Ethernet command sources.

- Resolve command and reference sources through P0220–P0228 and P0105.
- Prevent the inactive transport from actuating the drive.
- Use a monotonic clock and deterministic `tick(dt)` operation, with a proposed simulation interval of 20 ms.
- Inject the clock in unit tests; do not generate random telemetry.

### State priority

| Condition | Model response |
| --- | --- |
| Fault, undervoltage or configuration | Inhibit drive operation |
| General disable | Remove electrical output |
| Run or JOG | Enable the selected ramp |
| Ramp stop | Remain in RUN until deceleration finishes |

Keep the run command, enable state, output frequency and shaft speed distinct. Reset must not clear an active fault cause. Verify reset edge and restart semantics against the programming manual; the provisional policy avoids unintended restarts.

## 2. Representative motor

| Quantity | Symbol | Reference value |
| --- | --- | ---: |
| Motor type | — | Three-phase induction |
| Number of poles | $p$ | 4 |
| Rated shaft power | $P_n$ | 750 W |
| Rated line-to-line voltage | $V_n$ | 220 V |
| Rated frequency | $f_n$ | 60 Hz |
| Rated shaft speed | $n_n$ | 1720 rpm |
| Rated current | $I_n$ | 3.5 A |
| Rated power factor | $\mathrm{PF}_n$ | 0.80 |
| Rated efficiency | $\eta$ | 0.80 |

> [!NOTE]
> These are illustrative, rounded inputs, not manufacturer nameplate data. The nominal current, power factor and efficiency are not exactly power-balanced. Use a consistent power model rather than independently forcing all nominal values.

The adjustable mechanical load is represented by $L\in[0,1]$. The model assumes scalar V/f control only; detailed switching, saturation, thermal and safety models are excluded.

## 3. Dynamics

### 3.1. Network reference

Let $r$ denote the signed network reference word and $d$ the direction multiplier, where $d=+1$ when control bit 2 is set and $d=-1$ otherwise.

$$
f_{\mathrm{ref}}=d\,\frac{r}{8192}\,f_n
$$

Here, $f_n$ corresponds to P0403. Resolve JOG and the selected reference source, then limit the running reference magnitude using P0133 and P0134. The target is zero on a stop command.

### 3.2. Acceleration and deceleration

The linear ramp slopes (programming manual chapter 14) are:

$$
a_{\mathrm{acc}}=\frac{f_{\max}}{t_{\mathrm{acc}}}
$$

$$
a_{\mathrm{dec}}=\frac{f_{\max}}{t_{\mathrm{dec}}}
$$

where $f_{\max}$ is P0134, and the ramp times come from P0100/P0101 or P0102/P0103.

At each simulation tick, move the output frequency toward the target without overshoot. For reversal, decelerate through zero before accelerating in the opposite direction.

General disable or a fault removes energized output immediately. An optional shaft-coast approximation may use a fixed time constant, separately from output frequency.

> [!IMPORTANT]
> The ramp base P0134 is confirmed by chapter 14. A zero network reference is treated as zero in the model; verify this choice on hardware. Quick stop is restricted for V/f control according to the RTU manual; full real-drive behavior is not claimed.

## 4. Telemetry equations

All equations below are proposed approximations. Let $f$ be the magnitude of energized output frequency.

### 4.1. Motor speed

Synchronous speed:

$$
n_s=\frac{120f}{p}
$$

Nominal slip:

$$
s_n=\frac{\frac{120f_n}{p}-n_n}{\frac{120f_n}{p}}
$$

Estimated shaft speed magnitude:

$$
n=n_s\left[1-\operatorname{clamp}(Ls_n,0,0.2)\right]
$$

Apply the rotation direction to obtain signed shaft speed. Speed quantities are expressed in rpm.

### 4.2. Output voltage and DC link

Approximate line-to-line output voltage:

$$
V=V_n\min\left(\frac{f}{f_n},1\right)
$$

Approximate DC-link voltage, independent of the run state:

$$
V_{\mathrm{DC}}\approx\sqrt{2}\,V_{\mathrm{supply}}
$$

### 4.3. Motor torque

Rated torque:

$$
T_n=\frac{P_n}{2\pi n_n/60}
$$

The load torque while running is approximated as:

$$
T=
\begin{cases}
LT_n, & f\leq f_n\\
LT_n\frac{f_n}{f}, & f>f_n
\end{cases}
$$

The second branch represents a simplified constant-power region above nominal frequency.

### 4.4. Motor current

Use a magnetizing-current component:

$$
I_0=0.4I_n
$$

The estimated current is:

$$
I=
\begin{cases}
\sqrt{I_0^2+L^2(I_n^2-I_0^2)}, & \text{output energized}\\
0, & \text{output disabled}
\end{cases}
$$

### 4.5. Power and power factor

Estimated mechanical power:

$$
P_m=\left|T\frac{2\pi n}{60}\right|
$$

Approximate electrical active power:

$$
P_e=\min\left(\frac{P_m}{\eta}+P_{\mathrm{loss}},\sqrt{3}VI\right)
$$

The provisional no-load loss term scales with frequency and decreases with load. The implementation uses 5% of rated shaft power at nominal frequency and no load. Its calibration remains open.

Power factor:

$$
\mathrm{PF}=
\begin{cases}
\frac{P_e}{\sqrt{3}VI}, & VI>0\\
0, & VI=0
\end{cases}
$$

P0010 provisionally maps to electrical output power; confirm its exact semantics before implementation.

### 4.6. Energy and operating time

For a time step $\Delta t$ in seconds and power in watts:

$$
E_{k+1}=E_k+\frac{P_e\Delta t}{3.6\times10^6}
$$

$$
h_{k+1}=h_k+\frac{\Delta t}{3600}
$$

Energy (P0044) is expressed in kWh. Operating time (P0043) accumulates only while enabled. Maintain floating-point accumulators internally and quantize only at the register boundary.

### 4.7. Network feedback

P0681 represents normalized, signed frequency-equivalent feedback. Confirm its relationship to shaft speed in V/f mode. P0005 reports the output frequency magnitude.

## 5. Functional terminals

### 5.1. Digital inputs

- DI1–DI4 are toggled through the UI.
- P0012 reports their actual logical states.
- Route inputs according to P0263–P0266 and the selected command source.
- Implement reset on transition and general-enable interlocking.
- Verify exact DI priority and polarity in chapter 15.

### 5.2. Analog input

AI1 accepts voltage or current according to the selected signal type. Normalize to percentage and apply gain, offset and filtering according to the manual. P0018 reports the processed value.

Use AI1 as the reference only when configured. Support factory remote AI/DI settings, not only network presets.

### 5.3. Digital outputs

Recompute DO1 and DO2 on every tick according to P0275/P0276.

| Configuration | Behavior |
| --- | --- |
| Factory DO1 | No fault |
| Factory DO2 | Frequency above threshold, with P0287/P0288 hysteresis |
| Network option 20 | Follow corresponding bits of P0695 |

### 5.4. Analog output

AO1 follows the process variable selected by P0251 or the network registers P0696/P0697/P0698, with gain and the configured voltage/current range applied.

For network-controlled output, 32767 represents 100%. P0014 reports percentage.

The implementation follows table 15.3 for speed and torque normalization. AO current and power scales use motor current/voltage as representative proxies for inverter ratings P0295/P0296. DO threshold hysteresis uses P0288 ± P0287. AI1 uses the factory dead-zone-inactive mapping between P0133 and P0134. Unused I/O bits remain zero.

## 6. Communication watchdog

Only one transport is active. Arm the watchdog after the first valid telegram, use monotonic elapsed time and disable it when the configured timeout is zero.

| Transport | Timeout parameter | Alarm | Fault | State |
| --- | --- | --- | --- | --- |
| RTU | P0314 | A0128 | F0228 | P0316 |
| TCP | P0806 | A0149 | F0249 | P0801 |

### 6.1. Error action (P0313)

| Value | Action |
| ---: | --- |
| 0 | No action |
| 1 | Ramp stop |
| 2 | General disable / coast |
| 3 | Switch to local |
| 4 | Switch to local retaining command and reference under documented conditions |
| 5 | Latch a fault regardless of command source |

For option 4, implement the supported HMI path; retention applies only under documented HMI/three-wire and HMI/electronic-potentiometer conditions. Unsupported combinations cannot claim retention.

Clear communication alarms on valid traffic recovery. Latched faults require reset after the cause clears. No timeout occurs during initial idle.

### 6.2. Communication interruption

UI interruption drops actual responses and does not refresh the watchdog for dropped traffic. A separate TCP disconnect scenario may close connections. Re-enabling communication permits requests again.

TCP module-access fault A0148/F0248 is injectable. P0849 reinitializes the virtual Ethernet interface and returns to zero.

## 7. Fault injection

| Code | Injected condition |
| --- | --- |
| F0021 | Undervoltage |
| F0022 | Overvoltage |
| F0051 | IGBT overtemperature |
| F0070 | Overcurrent |
| F0072 | Motor overload |

Communication faults from section 6 are also supported. The simulation panel synchronizes alarm/fault codes and the status word. Maintain current and last fault; clearing the injected cause is separate from resetting the drive.

Verify priority, multiple-fault behavior and exact code labels in chapter 18. The initial policy allows one active injected fault/alarm at a time. The supply slider and mechanical load represent environmental inputs; automatic physical protection curves are outside scope.

## 8. Verification

- Fake-clock ramp start, stop, reversal and limits.
- Local/remote routing and all supported control/status masks.
- Signed scaling, no-load and nominal trends.
- Zero output when disabled and monotonic energy accumulation.
- DI actions and AO/DO routing.
- Watchdog initial idle, recovery and all P0313 actions.
- Fault reset and prevention of unexpected restart.

Compare representative traces against a physical CFW500 when available.

## 9. Implementation boundaries

- The headless clock is advanced by the caller; use 20 ms ticks for timed scenarios.
- Electrical output and shaft speed drop to zero immediately on general disable or fault; shaft coasting is not modeled.
- Quick stop uses normal ramp deceleration in the scalar approximation, not a safety function.
- The supply slider updates DC-link voltage; electrical protection events are injected, not automatically inferred.
- Watchdog actions are modeled, but actual telegram suppression and TCP reconnect behavior require transport adapters. P0806 scaling is provisional.
- One injected alarm and fault cause can coexist; the first fault remains latched until reset, with injected alarms taking precedence over communication alarms.
- Hardware validation remains pending. See the [development guide](development.md) for running the tests.

---

[Project overview](../README.md) · [Parameter specification](parameter-specification.md) · [Architecture](architecture.md)
