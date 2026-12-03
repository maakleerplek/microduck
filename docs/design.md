# MicroDuck controller — rev C design notes

Two boards that replace the electronics of a MicroDuck while keeping its outside unchanged. Status: **design draft, not built or electrically validated**. Read "Open items" before ordering.

Rev C (2 December 2026): the body board no longer regulates the servo supply. The servos run on the switched battery voltage, as on the original MicroDuck, which shrinks the body board from 52 × 42 mm to 42 × 32 mm. The head board lost what that made unnecessary (the servo-enable and fault lines, the spare test pads) and the Qwiic port, and the neck cable went from 12 to 10 pins.

Both boards are generated from one netlist description each (`hardware/gen/head.py`, `hardware/gen/body.py`).

## 1. Architecture

The ESP32-S3 sits in the head, where the original robot has its computer. The body holds a small power board. This is the same split as the original MicroDuck, and it is why nothing has to be added to the outside of the robot.

```
 2S battery ─ wire pads ─ Q1/Q2 (reverse polarity + main switch) ─┬─ left leg servos   (battery voltage, 6.4–8.4 V)
                                                                  ├─ right leg servos
        BODY BOARD (42 × 32 mm, on the battery support            ├─ head servos
        between the hips), torso IMU (I²C)                        └─ 5 V / 2 A logic ─┐
                                                                                      │
                         10-pin locking cable through the neck: 5 V, I²C,             │
                         IMU interrupt, three servo data lines  ◄─────────────────────┘
                                                                                      │
        HEAD BOARD (65 × 30 mm, in place of the original computer)                    ▼
        ESP32-S3 ── 3 × half-duplex bus transceiver ── servo data lines
        head IMU, optional ToF / microphone / speaker amp / eye LEDs, USB-C, Wi-Fi / BLE to the offboard VLA host
```

- The locomotion policy runs on the ESP32-S3. A published ESP32-S3 port runs the MicroDuck policy in about 10 ms per pass, so 50 Hz is realistic.
- The offboard VLA sends high-level commands (velocity, head pose, behaviour) over Wi-Fi or BLE. Firmware should zero the command after a timeout so a radio drop-out leaves the robot balancing.
- No perception hardware is on the robot. A camera would need its own board and link; the head board has no expansion port.

### Where this differs from the requirements document

| Requirement | What rev C does | Why |
|---|---|---|
| Body board is the master with the ESP32 | Head board is the master | A 40 × 80 mm body master does not fit in the original trunk; it needed a 20 mm box behind the battery. Decided with the project owner |
| Regulated 5.0 V servo rail (PWR-01), BEC (PWR-02) | Servos on the switched battery voltage, 6.4–8.4 V | Decided with the project owner: do as the original does, to keep the body board small. This is above the XL330's 6.0 V rating; see open items |
| Two connectors per bus | One connector per bus | Board size |
| Fuse per bus | One 5 A fast fuse per servo chain (F11, F21, F31), against short circuits | Overload during normal walking peaks is limited only by firmware ([power.md](power.md)) |
| Servo enable per bus, hardware servo cut | None: the power switch turns the whole robot on and off | Simplicity; servo torque is switched over the bus |
| Battery voltage and current measurement | None on the board | Both servo types report their supply voltage over the bus |

The three independent buses, the torso and head IMUs and the two-board split are kept.

## 2. Head board (master)

65 × 30 mm (top corners R5.25, bottom corners R3), 4 layers, 1.6 mm, 78 parts on both sides. Supply, decoupling, USB layout, parts and assembly variants: [head-power.md](head-power.md). Same outline and hole pattern as a Pi Zero (58 × 23 mm, M2.5), so it mounts on the existing standoffs behind the face.

| Block | Part | Notes |
|---|---|---|
| MCU | ESP32-S3-WROOM-1-N16R8 | Antenna at one short end, over a copper-free area. The two mounting holes beside it need nylon screws |
| USB | USB-C, USBLC6 | Native USB for flashing and logs; on the bottom long edge, where the original board has its ports. D+/D− laid by hand as a pair on the top layer over unbroken ground, about 90 Ω differential on the assumed stack-up |
| Servo buses | 3 × 74LVC2G241 | DIR high = transmit; 10 k pull-down keeps each bus receiving through reset; 33 Ω series, 10 k pull-up on the data line. Enable the ESP32's internal pull-up on each RX pin |
| Head IMU | LSM6DSV16X, I²C 0x6A | On the head I²C bus with the ToF |
| ToF (optional) | VL53L1X | 22 mm to the robot's left of the board centre |
| Microphone (optional) | ICS-43434, I²S | On the back of the board; its bottom port opens to the front |
| Amplifier (optional) | MAX98357A, I²S | Speaker on a 2-pin JST PH |
| Eye LEDs (optional) | 2 × SK6812MINI | At the board centre |
| Supply | TLV62569 buck, 3.3 V | From the 5 V of the neck cable or from USB (diode-OR). On the back, behind the module; the 22 µF and 100 nF decoupling sit at the module's 3.3 V pin, fed from a 3.3 V plane on In2. Replaces the AP2112K LDO, which had no thermal margin with Wi-Fi transmitting continuously |
| Assembly variants | `full`, `base` | `base` leaves out the ToF, audio and eye-LED parts; per-variant BOM and placement files in `fab/variant_*` |
| Body link | JST GH 10-pin, top-entry | On the back of the board; see section 4 |

### Sensor positions against the face

The board centre lies on the eye centre in both robot variants (the camera lens axis of the original).

- **Eye LEDs:** 3 mm either side of the centre, behind the eye opening where the camera lens was. They need a diffuser or blank in place of the lens.
- **ToF:** 22 mm from the eye centre, behind an existing opening in both modelled faces (the XL330 face from `microduck_rl`: 10.5 × 5.5 mm; the kryakva face: 6 × 10.5 mm). An earlier note that the original face has no ToF opening was wrong ([mechanical.md](mechanical.md), section 7).
- **Microphone:** the face's microphone hole is 23 mm to the robot's right of the eye centre, which is where the ESP32 module sits. The microphone is instead near the board centre and hears through the cavity between face and board.
- **Recess:** the board sits about 12 mm behind the face. A ToF sensor that far back sees the edges of a 6 mm slot at its full 27° field of view; configure a narrower region of interest (15°) in firmware.

### ESP32-S3 pin map

| GPIO | Function | GPIO | Function |
|---|---|---|---|
| 4 / 5 / 6 | Left bus DIR / RX / TX | 38 / 39 | Head I²C SDA / SCL |
| 7 / 15 / 16 | Right bus DIR / RX / TX | 40 | Head IMU interrupt |
| 17 / 18 / 8 | Head bus DIR / RX / TX | 41 / 42 | I²S BCLK / WS |
| 9 / 10 | Body I²C SDA / SCL | 47 / 48 | I²S data out (amp) / in (mic) |
| 11 | Torso IMU interrupt | 21 | Eye LED data |
| 12 / 13 | Not used | 14 | ToF interrupt |
| 1 / 2 | Not used | 46 | Status LED |
| 19 / 20 | Native USB | 0 | BOOT button |
| 43 / 44 | UART0 on test pads | | |

The table mirrors the `GPIO` dictionary in `hardware/gen/head.py`, which is the source of truth.

## 3. Body board (power)

42 × 32 mm, 4 layers, **1.0 mm thick**, 49 parts. It sits on the front of the battery support between the hips, where the clones put their IMU board, and stays inside the 43 mm width of the original support plate.

- Parts on the front are at most 4.2 mm high, except the connectors (tallest other part: the inductor, 3.1 mm).
- Only a few 0603-size parts and the test pads are on the back, which stands 1.6 mm off the support.

| Function | Implementation |
|---|---|
| Battery input | Two wire pads (0.5 mm²) at the top edge, for the leads from the battery contact board above. 2S, 6.4–8.4 V |
| Reverse polarity and main switch | Back-to-back P-FETs (DMP3013SFV) directly below the wire pads; switch on a 2-pin JST SH (closed = on) |
| Servo supply | The switched battery voltage, unregulated, on an inner plane and the back of the board. One 5 A fuse per servo chain, 2 × 100 µF polymer bulk capacitors, 22 µF at each connector, a 10 V TVS |
| Logic supply | AP63205 5 V / 2 A for the head board, laid out by hand (4.7 µH Coilcraft XAL4030, 2 × 22 µF in, 2 × 22 µF out); AP2112K-3.3 for the IMU |
| Torso IMU | LSM6DSV16X, I²C 0x6A, interrupt to the head |
| Servo connectors | JST EH, one per bus, XL330 pinout: 1 GND, 2 VDD (after the chain's fuse), 3 DATA. Legs side-entry at the left and right edges, opening outwards; head chain top-entry in the centre |

Current budget, copper and fuse ratings, the buck design with capacitor DC-bias derating, exact part numbers and the bench test procedure are in [power.md](power.md).

What the firmware has to do now that the board does not:

- read the battery voltage from the servos and stop walking before the pack is empty (the pack's own protection is the last resort); treat missing voltage telemetry as a fault (power.md, section 3.6);
- for XL330 servos, configure the servo so that a charged 2S pack does not switch its torque off, as the original MicroDuck runtime does. Also set PWM Limit to about 71 % so the winding sees the rated 6 V on average and the stall current stays near 1.7 A per servo (power.md).

**XL330 settings (intentional trade-off).** The XL330 is rated 3.7–6.0 V (ROBOTIS e-manual); a 2S pack gives 6.4–8.4 V. Its Max Voltage Limit (address 32) is 70 = 7.0 V by default and cannot be set higher (range 31–70), so a charged pack is always above it. What Pollen's runtime does ([robotd-design.md](https://github.com/pollen-robotics/microduck/blob/main/docs/design/robotd-design.md), section 2.1) is to write **Shutdown (address 63) = 52** (0b110100: overload, electrical shock, overheating) instead of the factory 53. That clears bit 0, the input-voltage error, so the servo no longer drops torque when the supply exceeds Max Voltage Limit. Max Voltage Limit itself is not written and stays at 7.0 V. The same startup check writes Current Limit (38) = 1000 mA instead of 1750, Return Delay Time = 0, Baud Rate = 3 (1 Mbit/s) and PWM Slope = 255; EEPROM writes need torque off. Our firmware should do the same, check the values at every start, and read Present Input Voltage (144) for the battery monitor. This runs the servo above its rating on purpose, as the original robot does; it is not a manufacturer-approved operating point and may shorten servo life.

For HD-1910 servos see [hd1910.md](hd1910.md): their rating covers 8.4 V, and their own over-voltage protection is off by factory default.

## 4. Neck cable: JST GH 10-pin, locking, 1:1

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1, 2 | +5 V logic | 7 | Torso IMU interrupt (active low) |
| 3, 4 | GND | 8 | Left bus data |
| 5 | Body I²C SDA | 9 | Right bus data |
| 6 | Body I²C SCL | 10 | Head bus data |

### Connector orientation and cable path

The cable is a plain 1:1 cable (pin 1 to pin 1) and needs no twist:

- **Body board (J8):** top-entry, on the front of the board at the top centre, pin row horizontal, pin 1 towards the robot's right. The cable leaves forward through the gap between the two hip servos, then turns up through the opening in the middle of the trunk base and follows the neck.
- **Head board (J1):** top-entry, on the **back** of the board, pin row horizontal, pin 1 towards the robot's right. The cable arrives in the cavity behind the board (where the original computer's stack was) and plugs in from behind.

Both pin rows run left–right. The cable cannot stay flat, though: the opening in the trunk base is only 6 mm across, so the ten wires are laced into a round bundle of about Ø4.5 mm between the two connectors ([mechanical.md](mechanical.md), section 4).

The cavity behind the head board is 15.0 mm deep on the XL330 and 13.4 mm on the HD-1910. The trunk-base opening is 20 × 6 mm on the HD-1910; on the XL330 it is extended from 12 × 6 to 16 × 6 mm (section 5). Plugs and cable bundles are modelled in the CAD checks.

The head servo chain's power and data connector is on the body board (J31, directly below J8, same orientation), so the servo cable runs up the neck as in the original. ESD diodes for the data lines are on the body board.

### Independent power states

The head can run from USB with the body off, so the link must be safe with either board unpowered. The cable-side I²C pull-ups (2.2 kΩ) are on the head board. On the body board the torso IMU sits behind a TCA4307 hot-swap I²C buffer (U60), whose pins are high-impedance while the body is unpowered. An MCP120 supervisor (U61) enables the buffer only 150–700 ms after the body 5 V is above 4.25–4.50 V, and disables it on the way down before the head 3.3 V can sag. The IMU interrupt goes through an open-drain inverter (U62, 74LVC1G06) with power-off protection, so the cable line is active low with a 10 kΩ pull-up on the head. USB still never feeds the body, so the 5 V buck and the servo rail cannot be back-powered. The buffer also frees a stuck torso-IMU bus by itself.

Cable: about 250 mm (confirm on a dry fit), fine-stranded AWG 28 (AWG 26 on pins 1–4 if crimpable), laced into a round bundle, strain-relieved 20–30 mm from each connector. Body I²C at 400 kHz, 100 kHz fallback.

The power-state table, harness specification, firmware fault-handling requirements and the stress-test procedure are in [link.md](link.md).

## 5. Mechanical fit

All CAD work was done in SolidCraft; the scripts are in `cad/gen`. Two robot variants were checked.

| | XL330 (original) | HD-1910 (kryakva clone) |
|---|---|---|
| Geometry used | Pollen's meshes placed from the robot model; battery support as a STEP conversion | The clone's STEP assembly |
| Body board | On the battery support, board top edge 6.5 mm below the trunk base | Same position |
| Head board | In place of the Pi Zero | In place of the Radxa Zero 3W |
| Printed parts to replace | `cad/xl330/power_support_pcb`, `cad/xl330/trunk_base_opening` | `cad/hd1910/power_support_pcb` |

**Printed parts that change.** The battery support, in both variants. The board is narrower than its 43 mm plate, so the outline of the support stays as it is. The modified support has, on its front face:

- four bosses with holes for M2 heat-set inserts (Ø3.2 × 3.8 mm) at the board's corner holes;
- four pockets for the through-hole pins and solder joints on the back of the board.

On the XL330 variant also the trunk base: its cable slot is extended rearwards from x −6 to x −10 (16 × 6 mm instead of 12 × 6 mm, as on the kryakva clone), so the neck and head-servo bundles and the two battery leads pass where the hip links leave room. This change is only visible from below, between the legs; it was decided by the project owner on 3 December 2026 (`cad/gen/trunk_base_xl330.py`).

Plugs, cable bundles, battery leads and solder protrusions are modelled from the board files, and the legs were swept over the joint ranges of the robot model. Details, numbers and assumptions are in [mechanical.md](mechanical.md); everything is model-based, nothing was built. In short:

- **Boards at rest:** the body board, its components and its solder tails clear the battery support and the robot in both variants (nearest 0.53 mm on the HD-1910 and 0.89 mm on the XL330, both to the support, exact solids; the rest of the XL330 robot is meshes and was checked on them). On the HD-1910 the head board's original 3 mm top corners touched the inside of the top head shell (1.5 mm³); the top corners now have a 5.25 mm radius, which the model gives 0.5 mm clearance (the internally trimmed shell `cad/hd1910/top_head_shell_trimmed` stays an unused option).
- **Plugs:** the plugs on J8, J31, J11 and J21 clear the robot at rest.
- **Neck and head-servo cables:** they pass the 6 mm wide opening in the trunk base only as round bundles (about Ø4.5 and Ø3 mm), not as a flat 10-way cable. At the hip yaw limits the hip links close the channel below the opening from 12 mm to 1.9 mm (XL330) / 4.2 mm (HD-1910) in its middle, so the bundles must rise at the rear end of the opening (behind x −7) and be tied there. The kryakva opening reaches that far back; the XL330 one (x −6…+6) does not, and the modelled bundles are pinched by up to 2.2 mm.
- **Leg joints:** hip roll, hip pitch and knee alone never come within 2.5 mm of the body board; hip yaw at its limit reaches the cable bundles (above); the plugs themselves stay ≥ 1.75 mm from the legs. A fully folded leg (hip pitch and knee near ±90°) reaches the side leg plugs and the bottom of the board, in poses where the leg already touches the battery or a servo.
- **Battery leads:** they cannot go straight up from the pads (support shelf, trunk base and the right hip-yaw servo are in the way). Chosen route: from the pads, which sit at the top edge directly beside J8, sideways under the trunk base to the cable slot, up through it next to the bundles, between the two hip-yaw servos (15 mm gap) and over the top of the support to the contacts. On the XL330 this needs the extended slot (above). The route is modelled as a decision, not yet re-checked in the CAD after the slot change; see mechanical.md, section 5.

**After integration (3 December 2026):** boards and parts clear the solids in both variants; at the extreme hip-yaw angles the head-servo cable bundle (0.4–1.0 mm) and, on the XL330, one battery lead (0.5 mm) touch a hip link in the model. Numbers in mechanical.md, section "Results after integration".

**Not covered:** the fit of real parts, strain relief and access, the leg cables beyond their plugs, the neck cable through the moving neck, and parts without a 3D model (USB-C, LEDs, amplifier, switch connector).

## 6. Verification status

| Check (KiCad 9.0.4) | Head | Body |
|---|---|---|
| ERC | 0 errors, 3 warnings | 0 errors, 2 warnings |
| DRC violations (all checks on) | 1 warning (documented) | 0 |
| Unconnected pads | 0 | 0 |
| Schematic ↔ PCB parity | 0 issues | 0 issues |

- ERC warnings are pin-type notes (IMU strap pins tied to ground, amplifier pad tied to ground).
- All DRC checks run, silkscreen and library-footprint checks included. The head warning is U1's intentionally changed courtyard (lib_footprint_mismatch); the only waived findings are the edge-touching library silk of the USB-C receptacle and the ESP32 module. Both are explained in [fab.md](fab.md), together with the layer stack and the Gerber job-file fix.
- References are placed by the generator clear of pads, other silk and the board edge; references without a free spot (head C11 and R2, body R60–R62) appear only on the assembly drawing. Dangling router stubs are removed after routing.

Not done: no simulation, no thermal or signal-integrity analysis, nothing built or measured.

| Head board, top copper | Body board, top copper |
|---|---|
| ![Head board top copper](img/head_copper.png) | ![Body board top copper](img/body_copper.png) |

## 7. Open items before ordering

1. **XL330 on battery voltage.** A full 2S pack is 8.4 V; the XL330 is rated 3.7–6.0 V. The original MicroDuck runs them this way, with the input-voltage shutdown bit cleared (Shutdown = 52, section 3), but it is outside the manufacturer's rating and may shorten servo life. The HD-1910-C001 is rated 4–8.4 V.
2. **Feetech HD-1910 interface.** Feetech's HD-1910-C001 specification gives the supply range, signal levels, "AMP2.0-3P" connector and pin order 1 Signal, 2 Vcc, 3 GND; the adapter cable is drafted in [hd1910.md](hd1910.md). Still to check on a real servo: which end of the socket is pin 1, the mating housing, the servo's reply level. Test one servo of each variant on a current-limited supply before connecting a chain (procedure in hd1910.md).
3. **Battery current.** Budget, copper, vias, FET dissipation and connector loading are calculated in power.md; each servo chain now has a 5 A fuse against short circuits. Leg-chain peaks while standing up (about 6–8 A estimated) exceed the 3 A rating of a JST EH contact for up to a second, as they do between the servos of the chain; only the firmware limits overload. Nothing is measured yet (power.md, section 5).
4. **Brown-outs.** The 5 V logic stays in regulation down to about 5.4 V battery; whether 200 µF of bulk capacitance is enough for the servos needs measuring (power.md, sections 3.5 and 5).
5. **No battery monitor on the board.** A low battery is only seen through the voltage the servos report; the required firmware behaviour, including missing telemetry, is in power.md section 3.6.
6. **Neck cable signals and power states.** Three 1 Mbit/s data lines and I²C share one unshielded cable next to the servo wiring. Harness, I²C clock, firmware recovery and controlled states are specified in [link.md](link.md), but signal levels, rise times and error rates under servo traffic, Wi-Fi, load transients and neck movement, cable flex life and connector retention are untested (test procedure in link.md section 6). The I²C bus and the IMU interrupt are designed for independent power states (section 4); the servo data lines are not: in the USB-only state the head's 10 kΩ data pull-ups face unpowered servos (≤ 0.3 mA per line, servo input ratings unpublished), so firmware must keep the drivers receiving while the body is off, and the neck cable must only be plugged with everything off.
7. **Face openings.** The ToF sits behind an existing opening in both modelled faces (the XL330 face from `microduck_rl`, the kryakva face). The microphone hears through the eye opening and the cavity behind the face; the face stays original by decision (no extra hole), so microphone sensitivity is untested ([mechanical.md](mechanical.md), section 8).
8. **Part sourcing.** Head board: every BOM line has a manufacturer part number, checked on 3 December 2026, except the eye LEDs, whose SK6812MINI variant and pinout are still to be chosen ([head-power.md](head-power.md), section 5). Body board: power parts have exact manufacturer part numbers and constrained alternatives in [power.md](power.md) section 4; availability is not checked. AON7407 is not a substitute for the DMP3013SFV (gate rating ±8 V); AONR21357 is, subject to a land-pattern check.
9. **Battery wiring.** The battery contact board of the original robot (banana pins on top of the battery support) is still needed; the HD-1910 clone uses two bent contact strips on self-tapping screws in windows of its support's top cap. The leads run through the trunk-base cable slot (section 5); lead length, strain relief and the fit of real wire are to be checked on a dry fit ([mechanical.md](mechanical.md), sections 5 and 6).
10. **Policy mass model.** The electronics now weigh and sit differently from the original; update the simulation model before retraining or deploying a policy.
11. **Head supply and USB not measured.** The 3.3 V buck, the decoupling at the module and the USB pair are calculated, not tested; [head-power.md](head-power.md) has the bench procedures (3.3 V at the module during boot and sustained Wi-Fi, temperatures in the closed head, USB enumeration and flashing).

## 8. Regenerating

```bash
cd hardware/gen && ./build.sh
```

This rewrites the schematics, places and autoroutes both boards, runs ERC/DRC and exports `fab/` for each. It needs KiCad 9 and a freerouting 2.1 jar (`FREEROUTING_JAR`, or edit the path in `route.py`).

- The autorouter is not deterministic. Check `fab/drc.rpt` after every run and re-run a board that is not clean.
- This router version ignores its pass limit. `route.py` stops it with `router.job_timeout` (`JOB_TIMEOUT` seconds, default 240) and imports the best result so far.
- Edit the generator, not the KiCad files, or changes are lost on the next run. For small changes it is quicker to edit the KiCad boards by hand.

The CAD fit, all mechanical checks and the renders are re-run with `cad/gen/run_all.sh` (about 50 minutes; `--quick`, `--no-render`); see `cad/README.md` for what it needs.
