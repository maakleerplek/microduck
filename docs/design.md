# MicroDuck controller — rev B design notes

Two boards that replace the electronics of a MicroDuck while keeping its outside unchanged. Status: **design draft, not built or electrically validated**. Read "Open items" before ordering.

Both boards are generated from one netlist description each (`hardware/gen/head.py`, `hardware/gen/body.py`).

## 1. Architecture

The ESP32-S3 sits in the head, where the original robot has its computer. The body holds a small power board. This is the same split as the original MicroDuck, and it is why nothing has to be added to the outside of the robot.

```
 2S battery ─ wire pads ─ Q1/Q2 (reverse polarity + main switch) ─ 5 mΩ shunt + INA226 ─┬─ buck L ─ 5 V ─ left leg servos
                                                                                        ├─ buck R ─ 5 V ─ right leg servos
        BODY BOARD (52 × 42 mm, on the battery support between the hips)                ├─ buck H ─ 5 V ─ head servos
        torso IMU (I²C)                                                                 └─ 5 V / 2 A logic ─┐
                                                                                                            │
                         12-pin locking cable through the neck: 5 V, I²C, IMU interrupt,                    │
                         three servo data lines, servo enable, fault  ◄─────────────────────────────────────┘
                                                                                                            │
        HEAD BOARD (65 × 30 mm, in place of the original computer)                                          ▼
        ESP32-S3 ── 3 × half-duplex bus transceiver ── servo data lines
        head IMU, optional ToF / microphone / speaker amp / eye LEDs, USB-C, Wi-Fi / BLE to the offboard VLA host
```

- The locomotion policy runs on the ESP32-S3. A published ESP32-S3 port runs the MicroDuck policy in about 10 ms per pass, so 50 Hz is realistic.
- The offboard VLA sends high-level commands (velocity, head pose, behaviour) over Wi-Fi or BLE. Firmware should zero the command after a timeout so a radio drop-out leaves the robot balancing.
- No perception hardware is on the robot. A camera module can be added later on the head board's Qwiic port or next to it.

### Where this differs from the requirements document

| Requirement | What rev B does | Why |
|---|---|---|
| Body board is the master with the ESP32 | Head board is the master | A 40 × 80 mm body master does not fit in the original trunk; it needed a 20 mm box behind the battery. Decided with the project owner |
| External BEC (PWR-02, SHOULD) | Three on-board 5 V bucks | No room for an external BEC inside the trunk |
| Two connectors per bus | One connector per bus | The JST EH contact (3 A) matches the buck's continuous rating |
| Fuse per bus | No fuses | Each buck has cycle-by-cycle current limit and hiccup shutdown |
| Servo enable per bus | One enable for all three bucks | Only 12 pins in the neck cable |

The three independent buses, the 5.0 V rail, the torso and head IMUs, the hardware servo cut and the two-board split are kept.

## 2. Head board (master)

65 × 30 mm, 4 layers, 1.6 mm, parts on both sides. Same outline and hole pattern as a Pi Zero (58 × 23 mm, M2.5), so it mounts on the existing standoffs behind the face.

| Block | Part | Notes |
|---|---|---|
| MCU | ESP32-S3-WROOM-1-N16R8 | Antenna at one short end, over a copper-free area. The two mounting holes beside it need nylon screws |
| USB | USB-C, USBLC6 | Native USB for flashing and logs; on the bottom long edge, where the original board has its ports |
| Servo buses | 3 × 74LVC2G241 | DIR high = transmit; 10 k pull-down keeps each bus receiving through reset; 33 Ω series, 10 k pull-up on the data line. Enable the ESP32's internal pull-up on each RX pin |
| Head IMU | LSM6DSV16X, I²C 0x6A | On the head I²C bus with the ToF and the Qwiic port |
| ToF (optional) | VL53L1X | 22 mm to the robot's left of the board centre |
| Microphone (optional) | ICS-43434, I²S | On the back of the board; its bottom port opens to the front |
| Amplifier (optional) | MAX98357A, I²S | Speaker on a 2-pin JST PH |
| Eye LEDs (optional) | 2 × SK6812MINI | At the board centre |
| Supply | AP2112K-3.3 | From the 5 V of the neck cable or from USB (diode-OR) |

### Sensor positions against the face

The board centre lies on the eye centre in both robot variants (the camera lens axis of the original).

- **Eye LEDs:** 3 mm either side of the centre, behind the eye opening where the camera lens was. They need a diffuser or blank in place of the lens.
- **ToF:** behind the ToF slot of the HD-1910 (kryakva) face, 22 mm from the eye centre. The original alpha face mesh has no ToF opening; on that variant the sensor is blind unless a slot is cut.
- **Microphone:** the face's microphone hole is 23 mm to the robot's right of the eye centre, which is where the ESP32 module sits. The microphone is instead near the board centre and hears through the cavity between face and board.
- **Recess:** the board sits about 12 mm behind the face. A ToF sensor that far back sees the edges of a 6 mm slot at its full 27° field of view; configure a narrower region of interest (15°) in firmware.

### ESP32-S3 pin map

| GPIO | Function | GPIO | Function |
|---|---|---|---|
| 4 / 5 / 6 | Left bus TX / RX / DIR | 38 / 39 | Head I²C SDA / SCL |
| 7 / 15 / 16 | Right bus TX / RX / DIR | 40 | Head IMU interrupt |
| 17 / 18 / 8 | Head bus TX / RX / DIR | 41 / 42 | I²S BCLK / WS |
| 9 / 10 | Body I²C SDA / SCL | 47 / 48 | I²S data out (amp) / in (mic) |
| 11 | Torso IMU interrupt | 21 | Eye LED data |
| 12 | Servo enable | 14 | ToF interrupt |
| 13 | FAULT_N (input, or drive low to disarm) | 46 | Status LED |
| 19 / 20 | Native USB | 0 | BOOT button |
| 1 / 2 | Spare, on test pads | 43 / 44 | UART0 on test pads |

The table mirrors the `GPIO` dictionary in `hardware/gen/head.py`, which is the source of truth.

## 3. Body board (power)

52 × 42 mm, 4 layers, **1.0 mm thick**. It sits on the front of the battery support between the hips, where the clones put their IMU board. The bay is about 8 mm deep, so:

- parts on the front are at most 4.2 mm high, except the two top-entry connectors in the centre column, where the hips do not reach;
- only 0603-size parts are on the back, which stands 1.6 mm off the support.

| Function | Implementation |
|---|---|
| Battery input | Two wire pads for the leads from the battery contact board. 2S, 6.4–8.4 V |
| Reverse polarity and main switch | Back-to-back P-FETs; switch on a 2-pin JST SH (closed = on) |
| Measurement | 5 mΩ shunt + INA226 on the battery line: battery voltage and current, programmable alert |
| Servo supply | One TPS565208 buck per bus, 5.0 V |
| Logic supply | AP63205 5 V / 2 A for the head board; AP2112K-3.3 for the IMU and current monitor |
| Torso IMU | LSM6DSV16X, I²C 0x6A, interrupt to the head |
| Servo connectors | JST EH, one per bus, XL330 pinout: 1 GND, 2 VDD, 3 DATA. Legs side-entry on the board edges, head chain top-entry in the centre |

### The 5 V bucks

Values are from the TPS565208 datasheet (SLVSE72B): VFB 0.760 V, R1 54.9 k / R2 10.0 k for 5 V, 3.3 µH, 20–68 µF output, 0.1 µF bootstrap, 500 kHz, valley current limit 5.3 A minimum with hiccup, enable threshold 1.6 V with an internal 245 k pull-down.

- **Rating:** about 3 A continuous and 5 A peaks per bus. At 5 A continuous the junction would exceed its rating (estimate from the datasheet's RDS(on) and θJA).
- **Low battery:** the part's maximum duty is 83 %, so it needs about 6.0 V in before losses. At 6.4 V and 4–5 A the 5 V rail will sag. Set the firmware low-voltage cut-off no lower than 6.6 V.
- **Layout:** each buck is placed and wired by hand in the generator (wide tracks, vias into the planes); the autorouter only adds the feedback, bootstrap and enable lines.

### Servo power enable

All three bucks share `EN_BUS`. It is high only when all of these hold:

1. the head drives `SERVO_EN` high (off through reset: 100 k pull-down plus the bucks' own);
2. the kill loop on J5 is closed (2-pin JST SH; open = servos off);
3. `FAULT_N` is high. The INA226 alert pulls it low on over-current or under-voltage, and the head can pull it low too.

Logic power stays on in all three cases, so the head can report what happened.

## 4. Neck cable: JST GH 12-pin, locking, 1:1

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1, 2 | +5 V logic | 8 | Left bus data |
| 3, 4 | GND | 9 | Right bus data |
| 5 | Body I²C SDA | 10 | Head bus data |
| 6 | Body I²C SCL | 11 | Servo enable |
| 7 | Torso IMU interrupt | 12 | FAULT_N |

The head servo chain's power and data connector is on the body board (J31), so the servo cable runs up the neck as in the original. I²C pull-ups are on the head board; ESD diodes for the data lines are on the body board.

## 5. Mechanical fit

All CAD work was done in SolidCraft; the scripts are in `cad/gen`. Two robot variants were checked.

| | XL330 (original) | HD-1910 (kryakva clone) |
|---|---|---|
| Geometry used | Pollen's meshes placed from the robot model; battery support as a STEP conversion | The clone's STEP assembly |
| Body board | On the battery support, board top edge 6.5 mm below the trunk base | Same position |
| Head board | In place of the Pi Zero | In place of the Radxa Zero 3W |
| Printed part to replace | `cad/xl330/power_support_pcb` | `cad/hd1910/power_support_pcb` |

**The one printed part that changes** is the battery support. The plate is 43 mm wide and the board 52 mm, so the modified support has:

- two side rails that widen the plate to 53 mm and extend 5 mm below it;
- four bosses with holes for M2 heat-set inserts (Ø3.2 × 3.8 mm) at the board's corner holes;
- three pockets for the through-hole pins on the back of the board.

**Collision check (HD-1910 variant, exact solids):** the body board and all its parts clear the battery support, trunk base, shells, battery and hip parts. The head board clears the face, jaw and shells except for a 1.5 mm³ overlap with one rib of the top head shell at the board's top edge; trim that rib by about 1 mm.

**XL330 variant:** the same positions were used. The robot parts are meshes there, so the automatic collision check covers only the battery support; the rest was checked by eye in the renders.

**Not checked in either variant:** the legs at the limits of hip roll and yaw (only the rest pose and a hand calculation of the hip-yaw sweep), cable routing, and the fit of real parts.

## 6. Verification status

| Check (KiCad 9.0.4) | Head | Body |
|---|---|---|
| ERC | 0 errors, 3 warnings | 0 errors, 2 warnings |
| DRC violations | 0 | 2 warnings |
| Unconnected pads | 0 | 0 |
| Schematic ↔ PCB parity | 0 issues | 0 issues |

- ERC warnings are pin-type notes (IMU strap pins tied to ground, amplifier pad tied to ground).
- The two body DRC warnings are track ends that the import left a few micrometres short of their neighbour; the connections themselves are complete.
- Silkscreen checks and library-footprint comparison are switched off; silkscreen has not been tidied.

Not done: no simulation, no thermal or signal-integrity analysis, nothing built or measured.

## 7. Open items before ordering

1. **Feetech HD-1910 interface.** Connector pitch, pin order and logic level are unpublished. Measure a servo, then make the adapter cable. A 5.0 V rail is at the bottom of its range; torque needs measuring.
2. **Buck layout review.** The three converters are hand-placed but have not been reviewed by a power-electronics engineer or simulated. Check the input loop, the feedback routing and the thermal copper before trusting 3 A per bus.
3. **Battery current.** The bucks, the shunt and the battery FETs see up to about 8 A peaks from the battery. The path is laid as 1.0–1.5 mm tracks and planes and has not been checked for heating.
4. **Regenerative over-voltage.** Nothing clamps the 5 V rails below the XL330's 6.0 V limit. Whether the TPS565208 sinks current from a back-driven output is not stated in its datasheet. Measure the rails during falls and hard stops.
5. **Neck cable signals.** Three 1 Mbit/s data lines, I²C and the enable share one unshielded cable next to the servo wiring. I²C through a moving neck is the weakest point; if it proves unreliable, a differential buffer pair is the fallback.
6. **Head board orientation and openings.** The ToF has no opening in the original alpha face, and the microphone is not directly behind its hole (section 2).
7. **Part sourcing.** Supplier part numbers in the BOMs are partial and unverified. The P-FET (DMP3013SFV) was chosen by rating; AON7407 is the fallback.
8. **Battery wiring.** The leads from the battery contact board to the body board are not designed; the pads are at the bottom-left of the board.
9. **Policy mass model.** The electronics now weigh and sit differently from the original; update the simulation model before retraining or deploying a policy.

## 8. Regenerating

```bash
cd hardware/gen && ./build.sh
```

This rewrites the schematics, places and autoroutes both boards, runs ERC/DRC and exports `fab/` for each. It needs KiCad 9 and a freerouting 2.1 jar (`FREEROUTING_JAR`, or edit the path in `route.py`).

- The autorouter is not deterministic. Check `fab/drc.rpt` after every run and re-run a board that is not clean.
- This router version ignores its pass limit. `route.py` stops it with `router.job_timeout` (`JOB_TIMEOUT` seconds, default 240) and imports the best result so far.
- Edit the generator, not the KiCad files, or changes are lost on the next run. For small changes it is quicker to edit the KiCad boards by hand.

The CAD fit is `cd cad/gen && python3 fit.py hd1910` (or `xl330`); see `cad/README.md` for what it needs.
