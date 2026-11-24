# Behavioral model — revision 0.1

## State and time
Single drive instance with independent HMI, DI, serial and Ethernet command sources. Resolve each command/reference using P0220–228 and P0105; inactive transport cannot actuate drive. Use monotonic clock, deterministic tick(dt), no random telemetry. Suggested tick 20 ms; inject clock in tests. State priority: fault/undervoltage/configuration inhibits drive; general disable removes electrical output; run/JOG enables ramp; ramp stop remains RUN until decelerated. Separate run command, enable, output frequency and shaft speed. Fault reset must not clear an active cause; verify edge/restart semantics against programming manual, default conservative no unintended restart.

## Representative motor
Three-phase induction motor, four poles, 0.75 kW shaft rating, 220 V line-line, 60 Hz, 1720 rpm, 3.5 A, nominal PF 0.80, efficiency 0.80. These are illustrative rounded inputs, not manufacturer plate data; nominal current, PF and efficiency are not exactly power-balanced. Use one consistent power model rather than independently forcing all nominal values. Load L in [0,1] via Simulation panel. Scalar V/f only. No real switching, saturation, thermal or safety model.

## Dynamics
Signed commanded frequency from network word r: f_ref = r*P0403/8192 with direction bit applied. Resolve JOG and selected source, clamp magnitude to P0133/P0134 while running; zero target on stop. Verify zero-reference behavior and exact ramp base from chapter 14 before implementation. Provisional linear slope = P0134 / acceleration or deceleration time; tick moves toward target without overshoot. Reverse through zero using deceleration then acceleration. General disable/fault removes energized output immediately; optional shaft coast approximation with fixed time constant, distinct from output frequency. Quick stop is restricted for V/f per RTU manual; do not claim full real-drive behavior. 

## Telemetry equations (proposed)
Let f be magnitude of energized output frequency, fn nominal frequency, p=4, nn rated shaft speed, Pn rated shaft watts. 
- Synchronous rpm ns=120*f/p; nominal slip sn=(120*fn/p-nn)/(120*fn/p); estimated shaft rpm n=ns*(1-clamp(L*sn,0,0.2)), signed with direction.
- Line voltage V=Vn*min(f/fn,1); DC link approximate sqrt(2)*supply line voltage, independent of run state.
- Rated torque Tn=Pn/(2*pi*nn/60); load torque T=L*Tn when running; above nominal frequency limit torque by fn/f as simple constant-power approximation.
- Current I=sqrt(I0²+L²*(In²-I0²)) while energized, with I0=0.4*In; zero when output disabled.
- Mechanical power Pm=abs(T*n*2*pi/60); provisional electrical active power Pe=Pm/eta + no-load loss term (scaled by frequency and reduced with load); constrain Pe to sqrt(3)*V*I; PF=Pe/(sqrt(3)*V*I) when denominator positive, else zero. Choose loss calibration and validate nominal consistency in tests. P0010 maps electrical output power pending manual semantics verification.
- P0044 accumulates Pe*dt/3.6e6 kWh; P0043 accumulates enabled time dt/3600 h. Maintain floating internal accumulators; quantize only at register boundary.
- P0681 normalized signed frequency-equivalent feedback; verify relationship to shaft speed in V/f mode. P0005 output frequency magnitude.
No claims of electrical accuracy; intended for register and trend tests.

## Functional terminals
DI1–4 toggled by UI; P0012 reports actual logical states. Route according to P0263–266 and selected command source; reset on transition, general enable interlock; verify exact DI priority and polarity in chapter 15. AI1 UI accepts voltage/current according to selected signal, normalizes to percent, applies gain/offset/filter per manual; P0018 reports processed value; reference uses AI1 only when configured. Implement factory remote AI/DI settings, not just network presets.
DO1–2 recompute every tick according to P0275/276. Default DO1 no fault, DO2 frequency above threshold with P0287/288 hysteresis. Network option 20 follows P0695 bits. AO1 uses P0251 selected process value or network register P0696/697/698 (32767=100%), gain and configured voltage/current range; P0014 reports percentage. Verify normalization and exact thresholds before coding. Unused I/O bits zero.

## Communication watchdog
One active transport. Arm only after first valid telegram; use monotonic elapsed time. Zero disables. RTU P0314 -> A128/F228; TCP P0806 -> A149/F249. P0313 actions: 0 no action, 1 ramp stop, 2 general disable/coast, 3 local, 4 local retaining command/reference only under documented HMI/three-wire and HMI/E.P. conditions, 5 latched fault regardless of command source. For option 4 implement supported HMI path; unsupported source combinations cannot claim retention. Clear communication alarm on valid traffic recovery; latched fault requires reset after cause clears. P0316/P0801 reflect link/application state. No timeout on initial idle.
UI interruption drops actual responses (or closes TCP connections in separate disconnect scenario); do not refresh watchdog for dropped traffic. Re-enable permits requests. TCP module-access fault A148/F248 injectable; P0849 reinitializes virtual interface and resets parameter to zero.

## Fault injection
Simulation panel injects codes F21 undervoltage, F22 overvoltage, F51 IGBT overtemperature, F70 overcurrent, F72 motor overload, communication faults above; alarm/fault code and status word synchronized. Maintain current and last fault, clear injected cause separately from resetting. Priority/multiple faults and exact code labels to verify in chapter 18; initial policy one active injected fault/alarm at a time, documented. Supply slider and load are simulated environmental inputs; automatic physical protection curves out of scope.

## Tests
Fake-clock ramp start/stop/reversal and limits; local/remote routing; all control/status masks; signed scaling; no-load and nominal trends; zero output when disabled; energy monotonic; DI actions and AO/DO routing; watchdog initial idle, recovery, each P0313 action; fault reset and no unexpected restart. Compare representative traces to physical CFW500 when available.
