# MicroDuck controller — neck link (head ↔ body)

The 10-pin neck cable joins two boards with their own supplies: the head can run from USB alone, the body only runs from the battery. This document covers how the link behaves in every power state (issue #1), the harness, the firmware fault handling and the test procedure (issue #12).

**Status: design and analysis only. Nothing in this document has been built or measured.** Datasheet values are cited; values marked *estimate* are calculations or assumptions that the tests in section 6 must confirm.

## 1. What crosses the neck

| Pin | Net | Head side | Body side |
|---|---|---|---|
| 1, 2 | V5 | D1 (Schottky) into V5_SYS; D3 ESD | AP63205 output, U4 (3.3 V for the IMU side), U61 supervisor |
| 3, 4 | GND | | |
| 5, 6 | B_SDA, B_SCL | ESP32 GPIO9/10; R1/R2 2.2 kΩ to head 3.3 V | U60 TCA4307 SDAIN/SCLIN |
| 7 | B_IMU_INT (**active low**) | ESP32 GPIO11; R3 10 kΩ to head 3.3 V | U62 74LVC1G06 output (open drain) |
| 8–10 | DATA_L/R/H | 74LVC2G241 via 33 Ω; 10 kΩ pull-up to head 3.3 V | ESD diodes, servo connectors (servos on battery voltage) |

The pin map is unchanged from rev C (`LINK` in `hardware/gen/head.py`).

## 2. Design (issue #1)

### The problem in rev C

With the battery off and USB powering the head, R1/R2 pulled B_SDA/B_SCL to the head 3.3 V while the body 3.3 V was absent. Head D1 stops USB power reaching the body V5, so the torso IMU (LSM6DSV16X) was unpowered. Its control inputs are rated −0.3 V to VDDIO + 0.3 V (ST datasheet, table 9), so 3.3 V on an unpowered IMU violates the rating and powers the chip through its input structures. The interrupt line had the same kind of exposure in the other direction: the IMU's push-pull INT1 drove the cable directly.

### What rev C+ does

The torso IMU now sits behind an isolation stage on the body board. The IMU and its pull-ups see only the body 3.3 V; the cable sees only parts that are high-impedance when the body is off.

| Ref (body) | Part | Function |
|---|---|---|
| U60 | TCA4307DGKR | Hot-swap I²C buffer. IN side = cable, OUT side = torso IMU. Pins are high-impedance below UVLO (2.0–2.1 V) and while EN is low (TI datasheet SCPS270B, 7.3.5). Built-in stuck-bus recovery: if SDAOUT or SCLOUT stays low for 25–65 ms it disconnects, clocks SCLOUT up to 16 times and issues a STOP (7.4.4). Connects only after a STOP or 95–150 µs of idle bus on the IN side with the OUT side high (7.4.2). |
| R60, R61 | 10 kΩ | IMU-side pull-ups to the body 3.3 V |
| R62 | 10 kΩ | READY pull-up (datasheet recommendation; READY is not brought to the head) |
| U61 | MCP120T-450I/TT | Supervisor on V5, open-drain output on U60 EN. Trip 4.25–4.50 V; holds EN low 150–700 ms after V5 rises above the trip point, pulls it low about 10 µs (typ.) after V5 falls below it (Microchip DS11184D). |
| R63 | 10 kΩ | EN pull-up to the body 3.3 V (never above U61's own supply, V5) |
| U62 | SN74LVC1G06DCKR | Open-drain inverter for the IMU interrupt. Never drives the cable high; its output has Ioff partial-power-down protection, at most ±10 µA at 5.5 V when unpowered (TI SCES295AB). |
| C60–C62 | 100 nF | Decoupling |

Head board: R3 changes from a 100 kΩ pull-down to a **10 kΩ pull-up** to the head 3.3 V. The torso IMU interrupt on the cable is now **active low**: the IMU keeps its default active-high push-pull INT1 (its output is forced low after power-up, datasheet pin table), and U62 inverts it. A powered-off body leaves the line high, i.e. "no interrupt".

No other part changes. In particular head D1/D2, body U3/U4 and the V5 path are as before: USB never feeds the body, so the AP63205 output and the servo rail cannot be back-powered through the cable. The body's 3.3 V is left unpowered when only USB is present; the design makes that state safe instead of avoiding it.

Why EN is driven from V5: U60 has rise-time accelerators that source current from the *body* 3.3 V into the cable during rising edges. If the body 3.3 V were up while the head 3.3 V sagged (power-down without USB, see below), an accelerator pulse could lift the cable above the head 3.3 V. The supervisor disconnects U60 while V5 is still high enough that the head 3.3 V is in regulation, and reconnects it only long after both rails are up.

Why the pull-ups stay on the head: moving R1/R2 to the body would make a powered body back-feed the ESP32 whenever the head lost power. With the buffer, each side's pull-ups go to its own rail and nothing crosses.

Rejected alternatives: feeding the body V5 from USB (needs an ideal-diode or load switch on the AP63205 output to stop back-feed into VBAT through the buck's high-side body diode, plus a USB current budget for U4 and the board's LED; more parts in parts the body agent owns); a pass-FET level shifter such as PCA9306 (not isolating when one reference is at 0 V); TCA9517A (isolating, but no stuck-bus recovery and a static offset on one side).

## 3. Power-state analysis

Voltages relative to each board's own rail. "Head 3V3" = head AP2112K output, "body 3V3" = body U4 output.

Assumptions (*estimates*, to be checked by test T1): head D1 reverse leakage is tens of µA at 5 V; AP2112K accuracy ±1.5 % and dropout ≈ 0.25 V at 600 mA (AP2112 datasheet, not re-read for this work); head load on V5 0.1–0.5 A; capacitance on V5 + V5_SYS ≈ 155 µF.

| # | State | Body V5 / 3V3 | U60 | B_SDA/B_SCL | B_IMU_INT | Result |
|---|---|---|---|---|---|---|
| 1 | Nothing on | 0 / 0 | off | 0 | 0 | trivially safe |
| 2 | **USB only** (battery off) | ≤ ≈ 2 V *estimate* from D1 leakage (clamped by R7 + LED D3) / ≤ ≈ 2 V | below UVLO or EN low (V5 < 4.25 V) → high-Z | head 3.3 V on U60 IN pins (rated 0–5.5 V, independent of VCC). IMU pins see only R60/R61 to the body rail | head 3.3 V on U62 output: Ioff ≤ 10 µA | **safe**: no current path into the IMU; ESP32 pins only see head 3.3 V |
| 3 | Battery only | 5.0 / 3.3 | connected | both rails 3.3 V ±1.5 %; accelerator overshoot at most the rail difference, ≈ 0.1 V *estimate* | open drain to head pull-up | **safe** (within VDD + 0.3 V for ESP32 VIH max and IMU) |
| 4 | Battery and USB | 5.0 / 3.3 | connected | as 3 | as 3 | **safe**; head V5_SYS = higher of V5 and VBUS minus a diode |
| 5 | Switch off, no USB | falls with the head load, ≈ 3 V/ms *estimate* | EN low when V5 < 4.25–4.50 V (≈ 10 µs typ.). At that moment V5_SYS ≥ ≈ 3.9 V, head 3V3 still regulated (needs ≈ 3.55 V). V5 needs ≈ 140 µs *estimate* to fall from 4.25 V to ≈ 3.85 V | isolated before either 3.3 V rail falls | U62 never sources | **safe** |
| 6 | Switch off with USB | falls to state 2 | EN low, then UVLO | head stays at 3.3 V; IN pins high-Z | high = no interrupt | **safe**; firmware loses the torso IMU (section 5) |
| 7 | USB first, then battery on | rises | EN held low 150–700 ms after V5 > 4.5 V, then connects after an idle bus or STOP | head bus undisturbed (U60 connects between transactions) | | **safe**; torso IMU appears ≥ 150 ms after power-up |
| 8 | Battery first (no USB) | rises; head 3V3 follows behind D1 and rises slower (more capacitance) | EN low for ≥ 150 ms, so head 3V3 is settled before U60 connects | | | **safe** |
| 9 | Servo brown-out (battery sags, V5 < 4.25 V) | dips | disconnects, reconnects 150–700 ms after recovery | I²C transactions fail during the dip | | safe; firmware sees a torso-IMU outage |
| 10 | Hot-plug, head on USB, body off | as 2 | high-Z | as 2 | as 2 | **safe**, in any contact mating order |
| 11 | Hot-plug, body on, head off | head is powered through V5 as soon as pins 1–4 mate | precharges IN to ≈ 1 V through 100 kΩ, stays disconnected while IN is low | ≤ 10 µA into the unpowered head node: a few mV at the ESP32 pin | U62 never sources | I²C/INT **safe**. Servo data lines: see residual risk R2 |
| 12 | Cable pulled during operation (head on USB) | body stays on | IN floats; if OUT is held low > 25–65 ms U60 recovers and waits for idle | head pull-ups keep the head side high | high | safe; firmware sees NACKs |

### Residual risks (not solved by this change; outside the parts this change owns)

- **R1 — servo data lines, USB only.** In state 2 the head's 10 kΩ data pull-ups (R50–R52) hold DATA_L/R/H at 3.3 V while the servos are unpowered: at most ≈ 0.27 mA per line into each servo's input protection. The XL330 and HD-1910 input ratings are unpublished. The 74LVC2G241 drivers are in receive mode by default (10 kΩ DIR pull-downs), and firmware must not transmit while the body is unpowered (section 5.1). A hardware fix (e.g. driver outputs with Ioff behind a body-power-good signal) would need a spare neck pin or a head-side V5 sense, and belongs to the head board's owner.
- **R2 — servo data lines, body on and head off.** Only during cable insertion or with broken V5 wires: a servo's own data pull-up could feed the unpowered head 3.3 V rail through R50–R52 (10 kΩ). Current-limited, unquantified because the servo pull-up is unknown. Rule: plug the neck cable only with the battery off and USB unplugged.
- **R3 — GND mating last.** GH contacts have no mating sequence. If GND mates last on a powered board, signal pins carry the return current briefly. The I²C/INT parts are rated for this kind of live insertion; the servo data lines are not. Same rule as R2.

## 4. Harness (issue #12)

| Item | Specification |
|---|---|
| Connectors | JST GH, housing GHR-10V-S on both ends, contacts SSHL-002T-P0.2, 1:1 (pin 1 to pin 1), no twist. Contacts accept AWG 30–26, rated 1 A per contact and ≤ 30 mΩ (distributor data, check against the JST specification) |
| Length | **250 mm** *estimate*: J8 to J1 is about 170 mm in a straight line in the CAD (body J8 at trunk z ≈ −12 mm, head J1 at z ≈ 135 mm, 80 mm apart front to back), plus the path through the trunk-base opening and the neck and slack for neck travel. Cut to length on a dry fit: longest-path neck pose plus 20 mm. All calculations below use 350 mm as the upper bound |
| Wire | Pins 1–4: AWG 26 if crimpable, else AWG 28. Pins 5–10: AWG 28. Fine-stranded (≥ 19 strands), silicone or PTFE insulation, for repeated flexing |
| Construction | The ten wires laid flat in pin order, bending only across the width as described in design.md section 4. No overall shield, no twisting of signal wires into pairs (there are only two ground wires). Bundle with short heat-shrink sections or sleeving, not cable ties, in the flex zone |
| Strain relief | Fix the cable to the trunk and to the head 20–30 mm from each connector (printed clip or adhesive cable mount), so neck motion flexes the cable between the fixings and never pulls on the GH latch |
| Return paths | GND pins 3 and 4 carry the head supply return (up to about 1 A *estimate*, mostly the speaker amplifier), the I²C and interrupt returns and the return of the three servo data lines (head driver → servo → body GND → neck GND). Servo power never crosses the neck. Ground offset at 1 A: 2 × AWG 28 in parallel over 350 mm ≈ 0.04 Ω plus contacts ≈ 0.03 Ω → ≈ 70 mV *estimate*; logic noise margins are ≥ 0.4 V (below) |
| I²C clock | **400 kHz** nominal, **100 kHz** fallback. TCA4307 supports standard and fast mode only; do not use Fm+ (1 MHz) |

I²C electrical budget (*estimates*): cable side ≤ 45 pF (flat 1.25 mm pitch wire ≈ 60 pF/m × 0.35 m, ESP32 pin, TCA4307 CIO ≤ 10 pF, traces) with 2.2 kΩ: rise time 0.85·RC ≈ 85 ns, well under the 300 ns fast-mode limit, and well above the 1.25 V/µs slew the TCA4307 accelerators need; sink current 1.5 mA (TCA4307 VOL ≤ 0.4 V at 4 mA). IMU side ≈ 25 pF with 10 kΩ: ≈ 210 ns before the accelerators help. Low level at the ESP32 when the IMU drives: IMU VOL ≤ 0.2 V + buffer offset ≤ 0.1 V + ground offset ≈ 0.1 V ≈ 0.4 V against an ESP32 VIL of 0.25 × VDD ≈ 0.82 V.

Servo data lines: 1 Mbit/s (1 µs bit), driven by 74LVC2G241 through 33 Ω. A 350 mm cable has a delay of about 2 ns, so reflections settle well inside a bit. The risk is crosstalk from the fast driver edges onto a neighbouring idle line held only by its 10 kΩ pull-up, and ground bounce from shared returns. Whether this matters is decided by test T4, not assumed.

If tests fail, apply in this order and re-test: (1) I²C at 100 kHz; (2) slower driver edges with a larger series resistor (R40–R42, head board); (3) a ground-wrapped or shielded cable with the shield on GND at the body end; (4) a pin map with GND between the I²C pair and the data lines, which costs one V5 pin and limits the head to 1 A; (5) only then differential buffers. Changes 2 and 4 involve parts this change does not own.

## 5. Firmware requirements (fault handling)

There is no firmware in this repository. These are requirements for it.

### 5.1 Body power and torso IMU presence

- FW-1: The torso IMU (I²C 0x6A on GPIO9/10, WHO_AM_I = 0x70) is **present** only after a WHO_AM_I read succeeds. Because U60 connects only when V5 has been above 4.25–4.50 V for 150–700 ms, "present" also means the body supply and therefore the servo rail are up.
- FW-2: While the torso IMU is not present, poll WHO_AM_I every 100 ms and keep all three servo bus drivers in receive mode (DIR low). Never send servo packets with the torso IMU absent, except under an explicit service command (bench testing with an external servo supply).
- FW-3: On every transition to present: software-reset the IMU, reconfigure it completely (ODR, full scale, filters, INT1 routing), keep INT1 active high push-pull (U62 inverts it), and discard the first 50 ms of samples. Configure GPIO11 as an input with an interrupt on the **falling** edge (the cable line is active low); R3 provides the pull-up.

### 5.2 I²C errors and stuck bus

- FW-4: Per-transaction timeout 5 ms (a 14-byte burst read takes about 0.4 ms at 400 kHz).
- FW-5: On NACK or timeout, retry once. After 3 consecutive failed transactions: release the bus, read SDA/SCL as GPIO, send 9 SCL clocks and a STOP from the ESP32 (ESP-IDF bus reset), re-initialise the driver, then try WHO_AM_I.
  - SDA/SCL still low 100 ms after the pins were released: the fault is on the head side or in the cable, because U60 disconnects a stuck IMU side within 25–65 ms. Log it, and retry every 100 ms.
  - Lines high but no ACK: body unpowered, U60 still disconnected, or U60 busy with its own stuck-bus recovery (up to 65 ms plus 16 clocks at 5.5–14 kHz, ≈ 70 ms in all). Treat as **absent** (FW-2), not as a hard fault, for the first 1 s.
- FW-6: If the error rate over 10 s exceeds 1 % at 400 kHz, drop to 100 kHz and log it. Go back to 400 kHz only after a power cycle.
- FW-7: Torso IMU data is **stale** when no valid sample is newer than 40 ms (two 50 Hz control periods). Stale torso IMU → DEGRADED state (5.5).

### 5.3 Servo buses

- FW-8: Enable the ESP32 internal pull-up on each RX pin (GPIO5, 15, 18). The 74LVC2G241 receive output is high-impedance while DIR is high (transmitting), and the pull-up holds RX idle-high then. Expect no echo of transmitted bytes.
- FW-9: Direction turnaround: drive DIR from the UART's RTS output in hardware half-duplex mode (GPIO matrix, inverted if needed) or, failing that, return DIR low within 10 µs of the end of the last stop bit. Set each servo's return delay so that it starts replying at least 10 µs after the measured DIR release (XL330: Return Delay Time register; HD-1910: open item 2 in design.md). Verify both on a scope (T3).
- FW-10: Reply timeout per servo: return delay + reply length × 10 µs + 200 µs. For a sync read, the sum over the servos addressed plus 200 µs.
- FW-11: One retry per servo per control cycle if time allows. A servo that misses 3 consecutive cycles (60 ms) is **lost**. A lost servo, or a bus with any lost servo, → FAULT_HOLD (5.5). Check the hardware-error/alert bits in every status packet; voltage or temperature alerts → DEGRADED.

### 5.4 Remote command link

- FW-12: A remote command (velocity, head pose, behaviour) is valid for 300 ms. After 300 ms without a valid command, ramp the velocity command to zero over 0.5 s and keep balancing in place (RUN with zero command). After 5 s, stand still with the head centred. Radio loss alone never turns servo torque off.

### 5.5 Controlled states on communication loss

| State | Entered when | Behaviour | Left when |
|---|---|---|---|
| RUN | all checks good | normal policy | — |
| DEGRADED | torso IMU stale (FW-7), servo alert, or I²C downgraded with errors still present | stop the gait: ramp velocity to zero over 0.5 s, then hold the standing pose. Head IMU plus neck joint angles may replace the torso IMU for balance if that has been validated; otherwise hold the pose | torso IMU valid for 2 s and no alerts; the policy restarts only on a new command |
| FAULT_HOLD | a servo or bus lost (FW-11) | stop sending gait targets. Send the standing pose once to every reachable bus, then keep reading. Servos on a lost bus keep their last goal (servo behaviour on a silent bus to be verified per servo type, T5) | all servos reply for 2 s, then DEGRADED |
| SAFE_SIT | FAULT_HOLD for 5 s, or low battery (servo-reported voltage) | controlled sit-down over 2 s on the reachable buses, then torque off | operator reset |
| NO_BODY | torso IMU absent (FW-2), e.g. USB only | drivers in receive mode, no servo traffic, Wi-Fi/USB service only | torso IMU present |

## 6. Test procedure

Nothing below has been done. Record every result in a dated table, with the board revision, cable length and wire used.

Equipment: 4-channel scope ≥ 100 MHz with 10× probes and short ground springs, bench supply in place of the battery (current limit 3 A), USB power meter, I²C analyser or the scope's I²C decode, a frame or jig that moves the neck through its full range.

**T1 — power states (issue #1).** For each state 1–12 in section 3, measure on both boards: V5, V5_SYS, head and body 3V3, B_SDA, B_SCL, B_IMU_INT, U60 EN (LINK_EN) and READY (LINK_RDY), and at the IMU: VDD, SDA, SCL. Pass: no IMU pin above its VDDIO + 0.3 V, no ESP32 pin above head 3V3 + 0.3 V, at any time. Specifically:
- State 2: body V5 and body 3V3 must stay below the 4.25 V supervisor threshold and the 2.0 V UVLO respectively; record the actual values (they test the D1 leakage estimate). Measure the current from head 3.3 V into B_SDA/B_SCL/B_IMU_INT (≤ a few µA expected, beyond the R1/R2 path).
- States 5, 6 and 9: trigger on V5 falling through 4.4 V; capture LINK_EN, head 3V3, body 3V3, B_SDA, B_SCL with the ESP32 running continuous IMU reads. Pass: LINK_EN low before head 3V3 leaves regulation; no edge on B_SDA/B_SCL above head 3V3 + 0.3 V.
- States 7 and 8: capture V5, both 3V3 rails, LINK_EN and READY; confirm the 150–700 ms delay and that the first transaction after connection succeeds.
- States 10–12: insert and pull the cable 20 times in each powered combination that the rules allow (USB head, body off; both off), and 5 times in the forbidden ones only with current-limited supplies, recording any reset or damage.

**T2 — I²C signal quality.** At both cable ends and at the IMU: rise and fall time, VOL, overshoot, at 100 and 400 kHz. Pass: rise time ≤ 300 ns (400 kHz) at every point, VOL ≤ 0.4 V, overshoot ≤ 0.3 V above the local rail.

**T3 — servo bus timing.** For each bus with its real servos: DIR release to end of stop bit, servo reply start, glitches on RX during DIR changes. Pass: DIR released ≤ 10 µs after the stop bit, ≥ 10 µs margin to the reply start, no false start bits.

**T4 — stress run.** Run the full firmware for 30 min per condition, logging I²C errors, servo reply misses, CRC errors and torso-IMU outages, with the scope triggered on I²C errors and capturing the cable lines:
1. robot standing, all three buses at full sync-read rate;
2. plus Wi-Fi streaming continuously at maximum throughput, antenna near the cable;
3. plus load transients: repeated stand-ups and squats (peak servo current), speaker playing at full volume;
4. plus neck moving continuously through its full range;
5. walking on the floor with all of the above.
Pass (proposed, to be agreed): zero unrecovered faults; I²C error rate < 10⁻⁴ per transaction and servo reply misses < 10⁻⁴ per request; every error recovered within the times in section 5; no ground offset above 0.2 V between the GND pins of the two boards (measure differentially).

**T5 — fault injection.** With the robot on a stand: (a) short B_SDA to GND for 100 ms and for 2 s; (b) hold the IMU-side SDA low (at the R60 pad; there is no test point) to trigger U60's recovery; (c) unplug the neck cable with the head on USB; (d) unplug one servo cable per bus; (e) stop the radio commands; (f) switch the battery off and on while running on USB. Pass: the state machine enters the state in 5.5 within the stated times and returns to normal as specified; servos on a silent bus behave as assumed in FAULT_HOLD.

**T6 — flex and retention.** Cycle the neck through its full range 10 000 times (motorised), checking continuity of all ten wires every 1 000 cycles and running T4 condition 1 afterwards. Measure the GH plug withdrawal force with the latch engaged before and after (pull gauge, axial) and check that the strain relief keeps any pull off the connector at the neck extremes. Pass: no continuity loss, no change in T4 error rate, latch intact.

## 7. Open items

- Everything above needs hardware: no measurement has been made.
- Servo data lines in the USB-only and hot-plug states (R1, R2): needs a decision on the head board.
- The servos' own behaviour on a silent bus and their input ratings (XL330, HD-1910).
- Final cable length and wire gauge after a dry fit in both robot variants.
- D1 reverse leakage and the resulting body V5 in the USB-only state (estimate only).
- Pass thresholds in T4 are proposals.
