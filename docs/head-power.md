# Head board: 3.3 V supply, ESP32 decoupling, USB pair, parts and variants

Analysis for issues #3, #4, #5 and the head half of #8 (rev C, December 2026). **Nothing here has been built or measured.** All numbers are calculations or datasheet values with the assumptions stated next to them. Each section ends with a bench procedure for when a board exists.

## 1. 3.3 V current budget (issue #4)

Which rail each block uses (from `hardware/gen/head.py`):

| Rail | Loads |
|---|---|
| +3V3 | ESP32-S3 module, head IMU, ToF, microphone, three bus transceivers, I²C and bus pull-ups, status LED |
| V5_SYS (≈ 4.4–4.9 V, after the D1/D2 diode-OR) | 3.3 V regulator input, speaker amplifier MAX98357A, eye LEDs SK6812MINI |

So the amplifier and the eye LEDs do **not** load the 3.3 V regulator.

| +3V3 load | Sustained worst case | Short peak | Source |
|---|---|---|---|
| ESP32-S3-WROOM-1, Wi-Fi TX 802.11b 1 Mbps at 20.5 dBm, 100 % duty | 355 mA | | WROOM-1 datasheet v1.8, table 6-4 |
| CPU at 240 MHz, both cores busy (increment over idle) | 60 mA | | ESP32-S3 datasheet v2.2, table 5-9 (107.9 − 47.6 mA). Assumption: the TX figure includes only an idle CPU |
| Octal PSRAM and flash traffic | 20 mA | | **Assumption, not from a datasheet** |
| ToF VL53L1X, ranging | 18 mA | 40 mA | VL53L1X datasheet, table 15 and note 3 |
| IMU LSM6DSV16X, high-performance mode | 0.65 mA | | LSM6DSV16X datasheet |
| Microphone ICS-43434 | < 1 mA | | not checked against the datasheet |
| 3 × 74LVC2G241 driving the bus lines at 1 Mbit/s | 15 mA | | estimate (10 k pull-ups plus cable capacitance) |
| I²C pull-ups, 4 × 2.2 k, all low | 6 mA | | 3.3 V / 2.2 k each |
| Other pull-ups, status LED | 3 mA | | |
| **Total** | **≈ 480 mA** | **≈ 520 mA** | |

Espressif asks for a supply that can deliver at least 500 mA (module datasheet table 6-2). Typical robot use (Wi-Fi bursts, not continuous transmission) averages far less, perhaps 100–200 mA, but nothing in the firmware prevents sustained transmission (OTA update, streaming telemetry), so the regulator is sized for the worst case.

## 2. Regulator: AP2112K replaced by a buck (issue #4)

### The old LDO

Dissipation P = (V_IN − 3.3 V) × I_OUT.

- V_IN worst case for dissipation: USB VBUS up to 5.25 V minus a low Schottky drop of about 0.3 V gives 4.95 V. (The body board's AP63205 gives about 5.0 V minus the same drop; its tolerance was not checked.)
- At 480 mA: P = 1.65 V × 0.48 A = **0.79 W**. At a typical 4.6 V: 0.62 W.
- AP2112 datasheet (DS39724 rev. 2-2): θJA = 184 °C/W for SOT-23-5 (no heatsink, JEDEC board), T_J max 150 °C, thermal shutdown 160 °C.
- Temperature rise: 0.79 W × 184 °C/W = **145 °C**, or 114 °C at 4.6 V. Even if this 4-layer board halved θJA, the rise at a 50–65 °C head ambient would put the junction at or past the 150 °C limit; the part would cycle in thermal shutdown during sustained transmission.
- At a 150 mA average the rise is about 36 °C, which is why a light-use prototype may never show the problem.

Conclusion: no thermal margin for the sustained case. A larger LDO package (SOT-89, θJA 120 °C/W in the same datasheet) still gives about 95 °C rise. The heat has to be removed at the source, so the regulator becomes a buck.

### The new buck

**TI TLV62569DBVR** (SOT-23-5, 2 A, 1.5 MHz, 100 % duty mode, VIN 2.5–5.5 V) with a **Würth 74438324022** 2.2 µH inductor (WE-MAPI 2512, Isat(10 %) 1.85 A, RDC 141 mΩ max, 1.2 mm). The values follow the datasheet (SLVSDG1C):

- Feedback: R4 = 226 k, R5 = 49.9 k (1 %): V_OUT = 0.6 V × (1 + 226/49.9) = 3.32 V (FB 0.588–0.612 V, so 3.25–3.38 V including the FB tolerance only).
- L = 2.2 µH with 10–47 µF output is the datasheet's recommended combination (table 4). Output: C3 22 µF at the buck plus C10 22 µF at the module (about 14.6 µF each at 3.3 V after DC bias, Murata curve), plus the 100 nF parts and the module's internal capacitors. That is about 30 µF effective, inside the proven range.
- Inductor peak current: ΔI_L = 3.3 × (1 − 3.3/4.95) / (2.2 µH × 1.5 MHz) = 0.33 A, so I_L,max = 0.6 + 0.17 = 0.77 A at the 600 mA design point. Isat 1.85 A leaves margin for a ±30 % inductance tolerance.
- Input: C4 10 µF 25 V (about 4.8 µF at 5 V) next to the IC, plus C1/C2 on V5_SYS.

Dissipation estimate at 480 mA (V_IN 4.95 V, D = 0.67):

| Loss | Value | Basis |
|---|---|---|
| Switch conduction | 20 mW | 0.48² × (0.67 × 100 mΩ + 0.33 × 60 mΩ), datasheet R_DS(on) |
| Switching, gate drive, quiescent | ≈ 50 mW | **estimate**; the datasheet gives no breakdown and no 3.3 V efficiency curve |
| Inductor DCR | 32 mW | 0.48² × 141 mΩ |

IC loss about 70 mW; doubled for margin, 0.14 W × 188.2 °C/W (DBV θJA) = **26 °C rise**. With an assumed 65 °C head ambient (the ESP32-S3-WROOM-1-N16R8's own ambient limit) the junction stays near 91 °C, against 125 °C recommended. Input current from V5_SYS drops from 480 mA (LDO) to about 380 mA, which also relieves D1/D2 and the body board's 5 V supply.

Remaining concerns:

- **Absolute maximum VIN is 6 V** (AP2112: 6.5 V). V5_SYS sits behind a Schottky diode and the 100 µF polymer capacitor C2, which should absorb USB hot-plug ringing, but this is not verified.
- **Switching noise.** L1 is a shielded part, on the back behind the module, about 11 mm from the antenna keep-out edge; check Wi-Fi sensitivity on the bench (below).
- **Heat under the module.** The buck's 0.1 W or so is released behind the ESP32 module, which is itself the main heat source.
- The ESP32 module itself dissipates about 1.4 W when transmitting continuously and is rated for 65 °C ambient (R8 version with octal PSRAM; 85 °C with PSRAM ECC enabled). Head ambient temperature has not been estimated; it is the larger thermal question.

### Bench procedure (open)

1. Supply the head from the neck connector at 5.0 V through a current meter; repeat from USB only.
2. Firmware: continuous Wi-Fi transmission at maximum power (iperf UDP upload, or Espressif's RF test firmware at 100 % duty), both cores loaded, ToF ranging at 10 Hz, IMU at full rate.
3. Record 3.3 V at C11 with a short ground spring (scope, 20 MHz bandwidth limit): minimum during boot and RF calibration, ripple, and any dip on TX bursts. Pass: never below 3.0 V.
4. After 30 minutes, closed head, room at 25 °C: thermocouple or IR on U2, L1 and the module shield. Repeat in a 40 °C environment if possible.
5. Compare Wi-Fi RSSI and throughput against the same board powered from a bench 3.3 V supply at C10 (buck disabled by lifting L1) to catch desense.

## 3. ESP32 decoupling (issue #3)

C11 (100 nF) and C10 (22 µF) now sit directly below U1 pad 2 (3V3) and pad 1 (GND) on the front, in the corner next to the antenna keep-out:

- Supply: U1 pad 2 → C11 pad → C10 pad with a 0.8 mm hand-laid track, about 3.5 mm in total. Two vias (0.6/0.3 mm) next to C10 connect it to the 3.3 V plane on In2 and to a 0.6 mm back-side track that runs about 20 mm to the buck's output capacitor C3.
- Ground: U1 pad 1 → C11 → C10 with a 0.8 mm track, two ground vias at C10 into the In1 ground plane.
- Previously the capacitors were about 21 mm from pad 2 and the regulator about 30 mm away.
- The buck (U2, L1, C3, C4, R4, R5) sits on the back behind the module, between the module's pad rows and clear of its thermal vias. It could not go directly behind C10: the area behind the bus transceivers is needed for their vias, and the board would not route with the buck there.
- In2 is now a 3.3 V plane (it was routing plus a ground pour). The router connects every 3.3 V pad to it through a via, as it does for ground on In1. Plane resistance between the buck and C10 is a few milliohms (0.5 oz inner copper assumed), in parallel with the back track.

This copper is laid by `supply_path()` in `hardware/gen/head_pcb.py`, so it survives re-routing. To make the board route with the decoupling in that corner, the three bus transceivers stand upright under the module's pins, their DIR and bus-line pin pairs are tied under each part by hand (`transceiver_ties()`), and the module pins of each bus are now in the order DIR, RX, TX (GPIO 4/5/6, 7/15/16, 17/18/8). Firmware must use the new pin map in design.md.

Bench check: steps 2–3 above, probing at C11. Boot (RF calibration) and sustained TX with the sensors active must stay above 3.0 V at the module pin.

## 4. USB pair (issue #5)

D+ and D− are laid by hand (`usb_pair()` in `head_pcb.py`), on F.Cu only, from the USB-C pads through the USBLC6 (U3) to module pins 13/14:

- U3 is turned 180° so its connector-side pins face the connector and its module-side pins face the module; the pair runs without crossing and without vias.
- The connector's two D− pads are tied above the pad row and the two D+ pads below it, under the connector body, so that tie also needs no via. CC1, which ends up between the pair and the connector, leaves through a via under the connector body.
- The ESD part's ground and VBUS pins leave through vias placed between the signals of the pair.
- Rule areas keep the autorouter's tracks and vias off In1 under the whole pair, so the reference plane under it is unbroken. Other signals may cross under it only on In2 or B.Cu, behind the In1 ground plane.

Geometry: 0.25 mm tracks with a 0.16 mm gap. Assumed stack-up JLCPCB JLC04161H-7628 (F.Cu to In1 prepreg 0.21 mm, εr ≈ 4.4, 1 oz outer copper). This stack-up is an assumption: check it against the fab's current data at order time. Edge-coupled microstrip approximation (IPC-2141): Z0 = 87/√(εr + 1.41) × ln(5.98 h / (0.8 w + t)) ≈ 60 Ω; Z_diff = 2 Z0 (1 − 0.48 e^(−0.96 s/h)) ≈ **92 Ω**. The F.Cu ground pour 0.25 mm beside the pair lowers this by a few ohms (not calculated). Confirm with the fab's impedance calculator, or order impedance control if needed. At USB full speed (12 Mbit/s) the run of about 20 mm is electrically short; the main gain is the unbroken return path and the absence of layer changes.

Lengths in the generated board (pad to pad, F.Cu only, no vias on either net; the connector's A/B tie stubs included): D+ 16.2 mm connector→U3 plus 7.2 mm U3→module = 23.4 mm; D− 12.0 + 11.2 = 23.1 mm. Each segment is unequal because the ESD part's pins are 1.9 mm apart, but the totals match within 0.3 mm. Before: 22.7 and 19.3 mm, with four vias and three layers on D+.

The rest of the router's work still runs on In1 in places (about 250 mm of tracks), so the In1 ground plane is unbroken under the USB pair but not everywhere else.

Bench procedure (open): enumerate and flash (`esptool` write_flash at 921600 baud, then native USB-CDC) 20 times each with (a) a 0.3 m and a 2 m cable, (b) powered from USB only and from the body board with USB connected, (c) both plug orientations. Any failure to enumerate or a flash verify error fails the test.

## 5. Parts and assembly variants (issue #8, head board)

Every head BOM line now carries a manufacturer and part number (`PART`, `CAP` and `yageo()` at the end of `hardware/gen/head.py`). They are written into the schematic (Manufacturer and MPN fields), `microduck_head.net.json` and the BOM. Parts, LCSC numbers, heights and ratings were checked on manufacturer or distributor pages on 3 December 2026; stock and lifecycle must be checked again at order time.

Points worth knowing:

- **Ceramic capacitors:** the common Murata GRM188 0603 parts (GRM188R71H104KA93D and similar) are marked "to be discontinued"; in-production equivalents are used (GCM188R71H104KA57D, GCM188R71C105KA64D, GRM188R61E475KE11D). Effective values at the working voltage (Murata typical curves): 10 µF 25 V 0805 ≈ 4.8 µF at 5 V; 22 µF 10 V 0805 ≈ 14.6 µF at 3.3 V; 4.7 µF 25 V 0603 ≈ 3.3 µF at 3.3 V.
- **C2:** KEMET T520D107M010ATE055 (polymer, 100 µF 10 V, 55 mΩ, 3.1 mm max). The ATE040 variant does not exist in the D case.
- **D10:** the blue LED has Vf ≈ 3.2 V, so from 3.3 V through 1 k it carries only about 0.1 mA and will be dim. Not changed.
- **J4:** the side-entry PH header is about 6 mm tall on the front of the board. The face is about 12 mm away; this was not checked in CAD.
- **Eye LEDs: still open.** OPSCO's orderable SK6812MINI variants (-HS, -012, -E) have different pin orders and heights, and none was checked against the KiCad footprint (pad 1 DOUT, 2 GND, 3 DIN, 4 VDD). Choose the variant and adapt the footprint before ordering the `full` variant.
- **Bottom side and rotation:** the placement file is KiCad's own (`--side both`). Bottom-side rotation and origin conventions differ between assemblers (JLCPCB in particular); review them in the assembler's preview. Not checked.

Variants (`OPTION` and `VARIANTS` in `head.py`):

| Variant | Fitted options | Not fitted |
|---|---|---|
| `full` | ToF, audio, eye LEDs | — |
| `base` | none | ToF: U6, C22, C23, R22, R23. Audio: U7, C30, R30, U8, R31, C31, C32, J4. Eye LEDs: D20, D21, R32, C33, C34 |

The KiCad schematic and board are generated with every part fitted; optional parts show an `OPTION: tof|audio|eyes` field on the schematic. `export.sh` writes `fab/variant_<name>/microduck_head_<name>_bom.csv` and `..._pos.csv` from the same netlist file, so a part marked DNP in a variant's BOM is also missing from its placement file. Not done: variant-specific assembly drawings and STEP models.
