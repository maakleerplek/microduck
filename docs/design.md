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
| Fuse per bus | No fuses | Board size; the battery pack's own protection is the only current limit |
| Servo enable per bus, hardware servo cut | None: the power switch turns the whole robot on and off | Simplicity; servo torque is switched over the bus |
| Battery voltage and current measurement | None on the board | Both servo types report their supply voltage over the bus |

The three independent buses, the torso and head IMUs and the two-board split are kept.

## 2. Head board (master)

65 × 30 mm, 4 layers, 1.6 mm, 73 parts on both sides. Same outline and hole pattern as a Pi Zero (58 × 23 mm, M2.5), so it mounts on the existing standoffs behind the face.

| Block | Part | Notes |
|---|---|---|
| MCU | ESP32-S3-WROOM-1-N16R8 | Antenna at one short end, over a copper-free area. The two mounting holes beside it need nylon screws |
| USB | USB-C, USBLC6 | Native USB for flashing and logs; on the bottom long edge, where the original board has its ports |
| Servo buses | 3 × 74LVC2G241 | DIR high = transmit; 10 k pull-down keeps each bus receiving through reset; 33 Ω series, 10 k pull-up on the data line. Enable the ESP32's internal pull-up on each RX pin |
| Head IMU | LSM6DSV16X, I²C 0x6A | On the head I²C bus with the ToF |
| ToF (optional) | VL53L1X | 22 mm to the robot's left of the board centre |
| Microphone (optional) | ICS-43434, I²S | On the back of the board; its bottom port opens to the front |
| Amplifier (optional) | MAX98357A, I²S | Speaker on a 2-pin JST PH |
| Eye LEDs (optional) | 2 × SK6812MINI | At the board centre |
| Supply | AP2112K-3.3 | From the 5 V of the neck cable or from USB (diode-OR) |
| Body link | JST GH 10-pin, top-entry | On the back of the board; see section 4 |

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
| 12 / 13 | Not used | 14 | ToF interrupt |
| 1 / 2 | Not used | 46 | Status LED |
| 19 / 20 | Native USB | 0 | BOOT button |
| 43 / 44 | UART0 on test pads | | |

The table mirrors the `GPIO` dictionary in `hardware/gen/head.py`, which is the source of truth.

## 3. Body board (power)

42 × 32 mm, 4 layers, **1.0 mm thick**, 45 parts. It sits on the front of the battery support between the hips, where the clones put their IMU board, and stays inside the 43 mm width of the original support plate.

- Parts on the front are at most 4.2 mm high, except the connectors.
- Only a few 0603-size parts and the test pads are on the back, which stands 1.6 mm off the support.

| Function | Implementation |
|---|---|
| Battery input | Two wire pads (0.5 mm²) at the top edge, for the leads from the battery contact board above. 2S, 6.4–8.4 V |
| Reverse polarity and main switch | Back-to-back P-FETs; switch on a 2-pin JST SH (closed = on) |
| Servo supply | The switched battery voltage, unregulated, on an inner plane and the back of the board. 2 × 100 µF bulk capacitors, 10 µF at each connector, a 10 V TVS |
| Logic supply | AP63205 5 V / 2 A for the head board; AP2112K-3.3 for the IMU |
| Torso IMU | LSM6DSV16X, I²C 0x6A, interrupt to the head |
| Servo connectors | JST EH, one per bus, XL330 pinout: 1 GND, 2 VDD, 3 DATA. Legs side-entry at the left and right edges, opening outwards; head chain top-entry in the centre |

What the firmware has to do now that the board does not:

- read the battery voltage from the servos and stop walking before the pack is empty (the pack's own protection is the last resort);
- for XL330 servos, raise the servo's voltage shutdown limit, as the original MicroDuck firmware does.

## 4. Neck cable: JST GH 10-pin, locking, 1:1

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1, 2 | +5 V logic | 7 | Torso IMU interrupt |
| 3, 4 | GND | 8 | Left bus data |
| 5 | Body I²C SDA | 9 | Right bus data |
| 6 | Body I²C SCL | 10 | Head bus data |

### Connector orientation and cable path

The cable is a plain 1:1 cable (pin 1 to pin 1) and needs no twist:

- **Body board (J8):** top-entry, on the front of the board at the top centre, pin row horizontal, pin 1 towards the robot's right. The cable leaves forward through the gap between the two hip servos, then turns up through the opening in the middle of the trunk base and follows the neck.
- **Head board (J1):** top-entry, on the **back** of the board, pin row horizontal, pin 1 towards the robot's right. The cable arrives in the cavity behind the board (where the original computer's stack was) and plugs in from behind.

Both pin rows run left–right, so a flat cable only bends across its width along the whole path.

The opening in the trunk base and the cavity behind the head board were measured on a section of the XL330 robot. On the HD-1910 variant the cavity is at least 13 mm deep; its trunk-base opening was not measured. Plugs and cables are not in the CAD model, so the collision check does not cover them.

The head servo chain's power and data connector is on the body board (J31, directly below J8, same orientation), so the servo cable runs up the neck as in the original. I²C pull-ups are on the head board; ESD diodes for the data lines are on the body board.

## 5. Mechanical fit

All CAD work was done in SolidCraft; the scripts are in `cad/gen`. Two robot variants were checked.

| | XL330 (original) | HD-1910 (kryakva clone) |
|---|---|---|
| Geometry used | Pollen's meshes placed from the robot model; battery support as a STEP conversion | The clone's STEP assembly |
| Body board | On the battery support, board top edge 6.5 mm below the trunk base | Same position |
| Head board | In place of the Pi Zero | In place of the Radxa Zero 3W |
| Printed part to replace | `cad/xl330/power_support_pcb` | `cad/hd1910/power_support_pcb` |

**The one printed part that changes** is the battery support. The board is narrower than its 43 mm plate, so the outline of the support stays as it is. The modified support has, on its front face:

- four bosses with holes for M2 heat-set inserts (Ø3.2 × 3.8 mm) at the board's corner holes;
- four pockets for the through-hole pins and solder joints on the back of the board.

Plugs, cable bundles, battery leads and solder protrusions are modelled from the board files, and the legs were swept over the joint ranges of the robot model. Details, numbers and assumptions are in [mechanical.md](mechanical.md); everything is model-based, nothing was built. In short:

- **Boards at rest:** the body board, its components and its solder tails clear the battery support and the robot in both variants (nearest 0.53 mm on the HD-1910 and 0.89 mm on the XL330, both to the support, exact solids; the rest of the XL330 robot is meshes and was checked on them). On the HD-1910 the head board's top corners touch the inside of the top head shell (1.5 mm³); a larger board corner radius or an internally trimmed shell (`cad/hd1910/top_head_shell_trimmed`, not adopted) would clear it.
- **Plugs:** the plugs on J8, J31, J11 and J21 clear the robot at rest.
- **Neck and head-servo cables:** they pass the 6 mm wide opening in the trunk base only as round bundles (about Ø4.5 and Ø3 mm), not as a flat 10-way cable. At the hip yaw limits the hip links close the channel below the opening from 12 mm to 1.9 mm (XL330) / 4.2 mm (HD-1910) in its middle, so the bundles must rise at the rear end of the opening (behind x −7) and be tied there. The kryakva opening reaches that far back; the XL330 one (x −6…+6) does not, and the modelled bundles are pinched by up to 2.2 mm.
- **Leg joints:** hip roll, hip pitch and knee alone never come within 2.5 mm of the body board; hip yaw at its limit reaches the cable bundles (above); the plugs themselves stay ≥ 1.75 mm from the legs. A fully folded leg (hip pitch and knee near ±90°) reaches the side leg plugs and the bottom of the board, in poses where the leg already touches the battery or a servo.
- **Battery leads:** no path yet from the pads at the top edge to the contacts above: the support shelf, the trunk base and the right hip yaw servo (2.5 mm in front of the support) are in the way. Options are listed in mechanical.md, section 5.

**Not covered:** the fit of real parts, strain relief and access, the leg cables beyond their plugs, the neck cable through the moving neck, and parts without a 3D model (USB-C, LEDs, amplifier, switch connector).

## 6. Verification status

| Check (KiCad 9.0.4) | Head | Body |
|---|---|---|
| ERC | 0 errors, 3 warnings | 0 errors, 2 warnings |
| DRC violations | 0 | 2 warnings |
| Unconnected pads | 0 | 0 |
| Schematic ↔ PCB parity | 0 issues | 0 issues |

- ERC warnings are pin-type notes (IMU strap pins tied to ground, amplifier pad tied to ground).
- The two body DRC warnings are short track ends that stop inside a pad or via (hand-laid battery track, autorouter stubs); the connections themselves are complete.
- Silkscreen checks and library-footprint comparison are switched off; silkscreen has not been tidied.

Not done: no simulation, no thermal or signal-integrity analysis, nothing built or measured.

| Head board, top copper | Body board, top copper |
|---|---|
| ![Head board top copper](img/head_copper.png) | ![Body board top copper](img/body_copper.png) |

## 7. Open items before ordering

1. **XL330 on battery voltage.** A full 2S pack is 8.4 V; the XL330 is rated 3.7–6.0 V. The original MicroDuck runs them this way with raised firmware limits, but it is outside the manufacturer's rating and may shorten servo life. The HD-1910 is rated to 8.4 V.
2. **Feetech HD-1910 interface.** Connector pitch, pin order and logic level are unpublished. Measure a servo, then make the adapter cable.
3. **Battery current.** The battery FETs, the planes and each 3 A connector contact see the full servo current, with peaks of about 8 A in total. Nothing on the board limits it, and it has not been checked for heating.
4. **Brown-outs.** Clones report the servo voltage sagging when the robot stands up. The board has 200 µF of bulk capacitance; whether that is enough needs measuring.
5. **No battery monitor on the board.** A low battery is only seen through the voltage the servos report.
6. **Neck cable signals.** Three 1 Mbit/s data lines and I²C share one unshielded cable next to the servo wiring. I²C through a moving neck is the weakest point; if it proves unreliable, a differential buffer pair is the fallback.
7. **Face openings.** The ToF sits behind an existing opening in both modelled faces (the XL330 face from `microduck_rl`, the kryakva face). The microphone hears through the eye opening; a hole in front of it would be a visible change and is not decided ([mechanical.md](mechanical.md), section 8).
8. **Part sourcing.** Supplier part numbers in the BOMs are partial and unverified. The P-FET (DMP3013SFV) was chosen by rating; AON7407 is the fallback.
9. **Battery wiring.** The battery contact board of the original robot (banana pins on top of the battery support) is still needed; the HD-1910 clone uses two bent contact strips on self-tapping screws in windows of its support's top cap. In the model the two leads from the contacts to the pads at the top edge of the body board have no clear path in either variant; a route has to be chosen ([mechanical.md](mechanical.md), sections 5 and 6).
10. **Policy mass model.** The electronics now weigh and sit differently from the original; update the simulation model before retraining or deploying a policy.

## 8. Regenerating

```bash
cd hardware/gen && ./build.sh
```

This rewrites the schematics, places and autoroutes both boards, runs ERC/DRC and exports `fab/` for each. It needs KiCad 9 and a freerouting 2.1 jar (`FREEROUTING_JAR`, or edit the path in `route.py`).

- The autorouter is not deterministic. Check `fab/drc.rpt` after every run and re-run a board that is not clean.
- This router version ignores its pass limit. `route.py` stops it with `router.job_timeout` (`JOB_TIMEOUT` seconds, default 240) and imports the best result so far.
- Edit the generator, not the KiCad files, or changes are lost on the next run. For small changes it is quicker to edit the KiCad boards by hand.

The CAD fit is `cd cad/gen && python3 fit.py hd1910` (or `xl330`); see `cad/README.md` for what it needs.
