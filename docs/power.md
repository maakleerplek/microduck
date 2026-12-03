# Body board power design (rev C)

Covers issues #2 (5 V buck stage), #7 (battery and servo current paths) and the body half of #8 (orderable parts).
**Nothing here has been built or measured.** Every current, temperature and capacitance below is a calculation or a value read from a manufacturer's document, with the assumption stated next to it. Section 5 is the bench procedure that has to replace the estimates with measurements.

Sources used (all read for this note, December 2026):

- Diodes AP63200/01/03/05 datasheet, DS41326 Rev. 3-2 (November 2024).
- Coilcraft XAL40xx datasheet, Document 806-1 (revised 02/25/26); Würth 74438357047 datasheet (WE-MAPI 4030).
- Murata GRM21BR61E226ME44 "Electrical Characteristics Data" sheet (DC-bias, impedance and ripple-heating curves).
- Littelfuse 437 series datasheet (revised 12/14/17).
- Diodes DMP3013SFV datasheet; AOS AON7407, AONR21357, AON7403 datasheets.
- ROBOTIS e-Manual, XL330-M288-T page (stall current, Current Limit and PWM Limit registers).
- KEMET T521D107M016ATE050: distributor listings only (the KEMET datasheet could not be downloaded); values marked *unverified*.

## 1. What changed on the board

| | Before (aaa643c) | Now |
|---|---|---|
| Battery FETs Q1/Q2 | Bottom left, 23 mm of 1.5 mm track on the back from the battery pad J1 | Directly below J1 at the top left. J1 → Q1 drain is a 3.7 mm wide pour on front and back with 4 vias; Q1/Q2 sources face each other and share one pour; Q2 drain enters the battery planes through 6 vias |
| Servo chain protection | None | One 5 A fast fuse per chain (F11 left leg, F21 right leg, F31 head), 1206, on the front. Connector pin 2 is now its own net (VS_L, VS_R, VS_H) |
| Buck input capacitor | One 10 µF 25 V 0805, 9.7 mm from VIN on the far side of L50 | Two 22 µF 25 V 0805 (C50, C58), C50's pads straddle VIN and GND of U3 (Figure 25 of the datasheet) |
| Bootstrap | 6.2 mm autorouted | C51 beside BST/SW, hand-laid (lengths in section 2.5) |
| Inductor L50 | "4.7u 2A", footprint FNR4030S | Coilcraft XAL4030-472MEC (alt. Würth 74438357047), KiCad footprint L_Coilcraft_XAL4030 |
| Output capacitors | 2 × 22 µF 10 V 0805 | 2 × 22 µF 25 V 0805 (same part as the input and the connector capacitors) |
| U3 EN | Open (internal 1.5 µA pull-up) | Tied to VIN, as the datasheet allows; no high-impedance node next to the switch node |
| 5 V to the neck connector | Autorouted at 0.3 mm | Hand-laid 1.0 mm from C53 to J8 pins 1–2 |
| Bulk capacitors C1/C3 | "100u 16V polymer" | KEMET T521D107M016ATE050 (polymer tantalum, case D 7343-31) |

Unchanged on purpose: board outline, thickness, layer count, mounting holes, all through-hole positions (J1, J11, J21, J31) and therefore the pin pockets of the battery support, the positions of J8, J31, U5 and its capacitors, the servos running directly from the switched battery (no regulator), the 10 V TVS and 200 µF of bulk capacitance.

## 2. AP63205 5 V stage (#2)

### 2.1 Operating point

Input 6.4–8.4 V (2S Li-ion, empty to full). Output 5.0 V. f_SW = 1.1 MHz ± 6 % spread spectrum. Maximum load as specified for the head board: 2.0 A. The head board's realistic load is lower (ESP32-S3 Wi-Fi bursts about 0.35 A, speaker amplifier peaks around 1 A, rest below 0.1 A, all *estimates*), so 2 A is a design limit, not an expected continuous current.

### 2.2 Inductor

Ripple (datasheet Eq. 7), L = 4.7 µH nominal and −20 % (3.76 µH):

| V_IN | ΔI_L, 4.7 µH | ΔI_L, 3.76 µH |
|---|---|---|
| 8.4 V | 0.39 A | 0.49 A |
| 6.4 V | 0.21 A | 0.26 A |

Peak current at 2 A load: 2.0 + 0.49/2 = **2.25 A**, below the AP63205's minimum high-side current limit of 2.5 A, so the full 2 A is available over the whole battery range. In overload the inductor sees at most the peak limit (3.1 A max) for up to 2 ms before hiccup; with a shorted output the low-side valley limit (3.9 A max) plus one minimum on-time (80 ns × 8.4 V / 3.76 µH = 0.18 A) bounds it at about 4.1 A.

Requirements from this: L = 4.7 µH (datasheet Table 3); DC rating ≥ 1.35 × 2 A = 2.7 A (datasheet section 10); saturation well above 3.1 A, soft above 4.1 A; DCR < 100 mΩ; height ≤ 4.2 mm.

| | Coilcraft XAL4030-472MEC (chosen) | Würth 74438357047 (alternative) |
|---|---|---|
| L | 4.7 µH ± 20 % | 4.7 µH ± 20 % |
| I_sat | 4.6 A at 30 % drop (typ) | 4.15 A at 10 %, 8.2 A at 30 % (typ) |
| I_rms | 3.9 A (20 K rise), 5.1 A (40 K rise) | 5.1 A (40 K rise) |
| DCR | 40.1 mΩ typ, 44.1 mΩ max | 39.9 mΩ typ, 44 mΩ max |
| Size | 4.0 × 4.0 (footprint courtyard 4.3) × 3.1 mm max | 4.1 × 4.1 × 3.1 mm max |
| Land pattern | 0.98 × 3.4 mm pads (KiCad L_Coilcraft_XAL4030) | 0.98 × 3.35 mm pads; *same KiCad footprint not formally checked*, pad pitch to confirm before ordering |

At 2 A: DCR loss 2² × 44 mΩ = 0.18 W; temperature rise from DCR alone about 20 K × (2/3.9)² ≈ 5 K. Core loss at 1.1 MHz was not calculated (Coilcraft's loss calculator was not reachable); it is small at 0.4 A ripple but *unverified*. The DC rating margin is 3.9/2.0 = 1.95 (requirement 1.35), saturation margin against the 3.1 A current limit 4.6/3.1 = 1.48.

### 2.3 Ceramic capacitors under DC bias

One part for all 22 µF positions: **Murata GRM21BR61E226ME44L** (22 µF, 25 V, X5R, 0805, 1.25 mm thick). Its DC-bias curve (Murata characteristics sheet, 120 Hz / 0.5 V_rms; values read from the graph, ± 5 % reading error):

| DC bias | Change | Effective per capacitor |
|---|---|---|
| 5.0 V | about −52 % | about 10.5 µF |
| 6.4 V | about −65 % | about 7.7 µF |
| 8.4 V | about −74 % | about 5.7 µF |

Tolerance (± 20 %) and temperature (about −12 % at 85 °C) come on top.

- **Input (C50 + C58):** about 11.5 µF effective at 8.4 V, about 15 µF at 6.4 V (nominal tolerance). The datasheet asks for more than 10 µF of ceramic. One capacitor would have given 5.7 µF; that is why there are now two. RMS ripple current: I_out × √(D(1−D)) ≤ 1.0 A, shared by two capacitors; the datasheet's rule (rating > half the load current) and Murata's heating curve (a few kelvin at 1 A) are met.
- **Output (C52 + C53):** about 21 µF effective at 5 V. Datasheet Eq. 10, a 2 A load release with 5 % (250 mV) overshoot: C_out > L (I + ΔI/2)² / ((V+ΔV)² − V²) = 4.7 µH × 2.25² / (5.25² − 5²) = **9.2 µF** (11 µF with +20 % L). Margin about 2. The datasheet's recommended range is 22–68 µF of nominal ceramic; 2 × 22 µF matches its own application circuit. Output ripple estimate: ΔI/(8 f C) = 0.39 / (8 × 1.1 MHz × 21 µF) = 2.1 mV plus ESR (≈ 1.5 mΩ for two parts at 1 MHz from the impedance curve) ≈ 3 mV p-p.
- **Bootstrap C51:** 100 nF 16 V X7R 0603 (GRM188R71C104KA01D); it sees about 5 V, bias loss is irrelevant at 100 nF (datasheet: 100 nF is sufficient).
- 25 V parts are used at 5 V on the output on purpose: the same part as the input keeps the BOM to one line, and a 10 V 0805 22 µF loses even more at 5 V.

### 2.4 Thermal

Conduction loss in U3 at 2 A, 8.4 V (R_DS(on) 125 mΩ high side × D 0.6 + 68 mΩ low side × 0.4): 0.41 W; switching loss *not given in the datasheet*, assumed 0.2–0.3 W, total about 0.7 W. With the datasheet's θ_JA of 89 °C/W (single-layer board, 2 oz) that is +60 K; this board is four-layer with a local ground pour and 7 vias into the ground plane under the cell, so the real figure should be lower but is *not calculated*. At the likely head load of 0.5 A the loss is below 0.1 W. The datasheet asks for 2 oz outer copper for continuous 2 A; this board is ordered with 1 oz (see section 3.1), so a continuous 2 A load must be checked on the bench (section 5).

### 2.5 Layout (hand-laid, `buck_cell` in `hardware/gen/body_pcb.py`)

Placement follows the datasheet's Figure 25, rotated 90°: input capacitors next to the VIN/GND pin pair, bootstrap capacitor beside BST/SW, inductor beyond it, output capacitors beyond the inductor, feedback taken from the inductor's output pad around the outside of the inductor (no copper under it, as the inductor makers ask).

Measured in the generated board (centre-to-centre, KiCad 9 file of this commit):

| Item | Before | Now |
|---|---|---|
| U3 VIN pad → C50 VIN pad | 9.7 mm (straight line, far side of L50) | 1.9 mm, direct 0.6 mm track (C58 in parallel at 4.0 mm) |
| U3 GND pad → C50 ground pad | through vias and the planes | 1.9 mm, direct 0.6 mm track plus the local ground pour |
| BST loop (U3 BST → C51 → U3 SW) | LG_BST routed 6.21 mm | LG_BST 1.8 mm (0.4 mm track); C51's SW pad 1.8 mm from U3 SW, on the switch-node strip |
| Switch node, U3 SW → L50 pad | autorouted | 3.8 mm of 0.8 mm track through C51's SW pad |
| 5 V output → J8 | 0.3 mm autorouted | about 16 mm of 1.0 mm track (≈ 8 mΩ, 16 mV at 2 A) |

- Ground: one front pour joins U3 GND, both input and both output capacitor grounds, with 7 vias to the In1 ground plane; the input-capacitor return to U3 GND is on the top layer and does not use vias.
- Input: a front battery pour under C50/C58 with 4 vias to the battery planes (In2 and back).
- The autorouter only adds the 5 V branch to U4/C55 and the back-side loads. It is not forbidden from entering the cell, but the hand-laid copper leaves it no room; check the switch-node area after each re-route.

### 2.6 What is still open for #2

Startup, load steps, ripple and temperature over the battery and load range have to be measured (procedure in section 5). Inductor core loss and the real θ_JA of this layout are not calculated.

## 3. Battery and servo current paths (#7)

### 3.1 Assumptions

- **PCB fabrication** (to be confirmed with the chosen fab, *assumed*): 4 layers, 1.0 mm, outer copper 1 oz finished (35 µm), inner copper 0.5 oz (17.5 µm), via plating 18 µm minimum. Ordering 1 oz inner layers halves the plane resistance and costs little; recommended.
- Sheet resistance at 20 °C: 0.49 mΩ/□ (35 µm), 0.98 mΩ/□ (17.5 µm).
- Track and via current: IPC-2221 (I = k ΔT^0.44 A^0.725, k = 0.048 outer, 0.024 inner, A in mil²) as a conservative continuous rating. Short peaks are judged against copper heat capacity separately.
- **Servos:** XL330-M288-T stall current 1.11 A at 3.7 V, 1.47 A at 5.0 V, 1.74 A at 6.0 V (ROBOTIS). At 8.4 V, outside the rating, linear extrapolation gives about **2.4 A** (*extrapolated, not a published figure*). Standby 17 mA. Feetech HD-1910: no current data found; assume the same until measured.
- XL330 **PWM Limit** (address 36) applies in every operating mode. Setting it to 6.0/8.4 = 71 % (value 630) limits the average winding voltage to the rated 6 V and so the stall current to about 1.74 A at any battery voltage. **Current Limit** (address 38, 1750 mA default) applies only in current and current-based position modes.
- Load scenarios per leg chain (5 servos), all *estimates* until measured: walking average 0.2–0.4 A per servo; standing up, 3 loaded servos (hip pitch, knee, ankle) near stall for up to 1 s.

### 3.2 Current budget

| Case | Leg chain (J11 or J21) | Head chain (J31) | Common path (J1 → Q1/Q2) |
|---|---|---|---|
| Standby, torque off | 0.09 A | 0.09 A | 0.3 A (with logic) |
| Walking, average | 1.0–2.0 A | 0.2–0.5 A | 2.5–5 A (incl. about 0.4 A for the 5 V logic) |
| Stand-up peak, ≤ 1 s, PWM Limit 71 % | 3 × 1.74 + 2 × 0.3 = 5.8 A | ≤ 2 A | ≈ 12 A worst case, 6–8 A expected (docs/battery.md) |
| Stand-up peak, ≤ 1 s, no PWM limit at 8.4 V | 3 × 2.4 + 0.6 = 7.8 A | ≤ 2 A | ≈ 16 A worst case |
| All 5 servos of one chain stalled | 8.7 A (PWM-limited) / 12 A (not limited) | same | — |
| Hard short in a chain (pinched cable) | pack-limited: NP-F pack protection (12–18 A for the SmallRig, unknown for the others) or, with a hobby LiPo, tens of amps | | |

The **5 V logic** draws at most 5 V × 2 A / (0.85 × 6.4 V) ≈ 1.8 A from the battery (85 % efficiency *assumed*), typically 0.3–0.5 A.

### 3.3 Each element against the budget

| Element | Rating / resistance | Against the budget |
|---|---|---|
| Battery leads, 0.5 mm² | about 34 mΩ/m; typically 5–7 A continuous in free air (*general wiring figure*) | 2 × 5 cm ≈ 3.5 mΩ; 12 A peaks are short. OK |
| J1 → Q1 drain | 3.7 mm × 3 mm pour on front and back, 4 vias; ≈ 0.2 mΩ | Negligible. (Before: 23 mm of 1.5 mm track, ≈ 7.5 mΩ, IPC rating ≈ 4.3 A at 20 K) |
| Q1, Q2 DMP3013SFV | R_DS(on) ≤ 17 mΩ at V_GS = −4.5 V, ≤ 9.5 mΩ at −10 V (25 °C); here V_GS = −0.91 × V_BAT = −5.8 to −7.6 V. θ_JA 65 °C/W on 1 in² 2 oz, 134 °C/W on minimum pads | Walking 4 A: 4² × 17 mΩ = 0.27 W per FET, +20–30 K with this layout (θ_JA between the two datasheet cases, *estimate*). 12 A for 1 s: 2.4 W per FET; the transient thermal impedance at 1 s is well below θ_JA, so roughly +30–50 K (*estimate from the generic curve shape, not calculated*). At 1.4× hot R_DS(on) the numbers grow by 40 %. Acceptable for peaks; continuous currents above about 5 A are not. Body diode of Q1 only conducts with the switch open (logic and servos off apart from leakage) |
| Q2 drain → planes | 6 vias, 0.35 mm drill | IPC-2221 inner-conductor rating ≈ 1.1 A per via at 20 K (barrel 0.020 mm²) → 6.6 A continuous, resistance ≈ 0.15 mΩ for all six. Peaks of 12 A for 1 s heat the barrels little because they are tied to large copper. OK; continuous above 6 A not |
| Battery planes (In2 0.5 oz + back 1 oz, parallel) | ≈ 2 □ from Q2 to the far connector: ≈ 2 mΩ (In2) ∥ ≈ 1 mΩ (back) ≈ 0.7 mΩ | 6 A → 4 mV, 25 mW. OK |
| Fuse 0437005.WR | 15.9 mΩ cold; carries 100 % for ≥ 4 h, opens at 250 % (12.5 A) in ≤ 5 s and 350 % (17.5 A) in ≤ 1 s; melting I²t 2.3 A²s; 35 V DC, 50 A breaking; Littelfuse recommends ≤ 80 % (4 A) continuous | Walking (≤ 2 A) 40 % of rating; stand-up 5.8 A (116 %) for 1 s is far from the opening region; a 5-servo stall (8.7–12 A) opens it within seconds if the firmware has not reacted; a hard short opens it in milliseconds. Drop at 5.8 A: 92 mV |
| Fuse → connector tracks, 1.0 mm (J11, J21: plus a parallel 1.0 mm track on the back; J31: 1.5 mm) | IPC-2221 outer: 3.2 A per 1.0 mm track at 20 K | Single track: walking 2 A is +9 K. With the back-side duplicate the leg path takes 6.4 A at 20 K. A 5.8 A stand-up peak splits over both tracks |
| JST EH contact | 3 A per contact with AWG22 (JST); contact resistance not checked | Walking average below 3 A; stand-up peaks of 5.8–7.8 A exceed the rating for up to a second. The same contacts and cables carry the same current between the servos of the chain, so the board connector is not the weakest point of the chain; but nothing on the board limits a 3–5 A overload, only the firmware (PWM Limit, current monitoring) does |
| Ground return | In1 plane (thermal spokes 4 × 0.5 mm at the connector pins) + front ground pour (full connection) + 2 extra ground vias at each servo-connector ground pin and at the battery ground pad | Same order as the supply side |

### 3.4 Why fuses and not PTCs, and why 5 A

- The failure that board copper and cables cannot survive is a hard short in a leg cable (pinched in a joint). With a hobby LiPo nothing else limits that current; with an NP-F pack its protection may or may not trip first. A fuse per chain clears the short, keeps the other chains and the logic alive once it has opened, and protects the 1 mm tracks.
- A 1206 PTC that holds 3 A typically has a 6 V maximum voltage rating, which is below 8.4 V; higher-voltage PTCs at that hold current are larger and add 20–80 mΩ (≈ 0.3 V at 4 A) and slow, temperature-dependent tripping. *Not chosen; PTC values here are general, not from a specific datasheet.*
- 5 A rather than 4 A: 4 A would sit at 145 % during a 5.8 A stand-up peak and its 80 % continuous derating (3.2 A) is close to the walking current in a warm robot. 5 A trades some overload protection (it does not protect the 3 A contacts from a 3–5 A overload) for no nuisance trips. Overload is the firmware's job; the fuse is for faults. Choose 4 A instead only if bench measurements show the stand-up peaks per chain stay below about 3.5 A.
- The 50 A breaking rating is specified at 35 V DC; a LiPo short through about 70–80 mΩ of loop resistance can exceed 50 A. At 8.4 V this is usually tolerated by chip fuses but is outside the datasheet; for the LiPo option keep the inline fuse in the battery lead recommended in docs/battery.md.

### 3.5 Brown-outs and the 5 V logic

- The AP63205 keeps 5.0 V while V_BAT stays above about 5 V + 2 A × (125 mΩ + 44 mΩ) ≈ 5.35 V at full load and about 5.1 V at 0.5 A; below that it passes the battery through (100 % duty mode) and its UVLO is 3.06 V (falling). The head's 3.3 V regulator follows. A servo-induced sag from 7.4 V to 5.5 V therefore does not reset the head.
- The bulk capacitance (2 × 100 µF polymer + 5 × 22 µF ceramic at reduced bias) holds a 4 A step for only about 50 µs per volt of sag (C ΔV / I); it smooths PWM edges, it does not ride through stand-up peaks. The sag during a stand-up is set by pack internal resistance (NP-F 2S *assumed* 100–200 mΩ, about 1–2 V at 8–12 A) plus the 30–40 mΩ of the path on and to the board.
- Whether 200 µF is enough is a measurement (section 5, step 6), as the issue asks.

### 3.6 Low battery and missing telemetry (firmware requirements)

The board has no battery monitor; the battery voltage is known only from the servos (XL330 "Present Input Voltage", address 144, 0.1 V units).

1. Read the input voltage of at least one servo per chain at ≥ 1 Hz while walking.
2. Low battery: when the median of the readings stays below 6.8 V (3.4 V per cell) for 5 s, finish the step, sit down and disable torque; below 6.4 V at rest, refuse to stand up. The pack's own protection is the last resort, not the plan.
3. Missing telemetry: if no servo answers with a voltage for 2 s, treat it as a fault: stop walking, sit down if the bus allows, disable torque.
4. Set PWM Limit 71 % on XL330 servos (section 3.1); this limits stall current per servo and keeps the average winding voltage at the rated 6 V.
5. A blown fuse appears as a whole chain not answering on its bus; report it as such.

A divided-down battery voltage to an ESP32 ADC pin would need a pin in the neck cable, which is fully used; that is a change for the link side if it is wanted.

## 4. Body BOM (#8, body half)

Exact parts as now in `hardware/gen/body.py` (MPN field, exported to the BOM's MPN column). "Constrained alternative" lists what a substitute must meet.

| Ref | Part | Checked | Constrained alternative |
|---|---|---|---|
| U3 | Diodes AP63205WU-7 | Pinout TSOT26 1 FB, 2 EN, 3 VIN, 4 GND, 5 SW, 6 BST matches the KiCad symbol and footprint | — |
| L50 | Coilcraft XAL4030-472MEC | Section 2.2; height 3.1 mm max | Würth 74438357047; any 4.7 µH ± 20 %, I_sat ≥ 4 A, I_rms ≥ 3 A, DCR ≤ 60 mΩ, ≤ 4.3 × 4.3 × 3.2 mm, compatible pads |
| C50, C58, C52, C53, C10, C20, C30 | Murata GRM21BR61E226ME44L, 22 µF 25 V X5R 0805 | DC-bias curve read (section 2.3), 1.25 mm thick | 22 µF ≥ 25 V X5R/X7R 0805 with ≥ 5 µF at 8.4 V on its DC-bias curve |
| C51 | Murata GRM188R71C104KA01D, 100 nF 16 V X7R 0603 | — | 100 nF ≥ 16 V X7R 0603 |
| C1, C3 | KEMET T521D107M016ATE050, 100 µF 16 V polymer tantalum, case D (EIA 7343-31) | Height 2.8 mm (distributor listing), case D max 3.1 mm; 16 V at 8.4 V is 53 % of rating; ESR 50 mΩ, ripple 2.5 A (*distributor values, KEMET sheet not obtained*). LCSC C561874 (*from a search listing, check at order*) | 100 µF ≥ 16 V polymer (tantalum or aluminium), 7343 footprint, height ≤ 3.1 mm, ESR ≤ 100 mΩ. Not MnO₂ tantalum (surge failure on a battery rail) |
| Q1, Q2 | Diodes DMP3013SFV-7 | V_DS −30 V, V_GS ±25 V; with R1/R2 the gate sees −7.6 V at 8.4 V | **AONR21357** (AOS, −30 V, ±25 V, ≤ 12.3 mΩ at −4.5 V, DFN 3×3 EP, same S-S-S-G / D pin order; land-pattern compatibility with the PowerDI3333-8 footprint *not checked*). **AON7407 is not a substitute**: its V_GS rating is ±8 V, and this gate divider applies −7.6 V at a full pack (5 % margin) and more during transients clamped by the 10 V TVS. Using it would need R1 = R2 (−4.2 V) or a gate zener |
| F11, F21, F31 | Littelfuse 0437005.WR, 5 A fast, 1206 | Section 3.3 | 1206 fast-acting 5 A, ≥ 32 V DC, ≥ 50 A breaking, ≤ 20 mΩ cold, I²t ≥ 2 A²s |
| D1 | Littelfuse SMAJ10CA | Bidirectional, V_RWM 10 V | Any SMAJ10CA |
| U4 | Diodes AP2112K-3.3TRG1 (LCSC C51118) | unchanged | — |
| C54, C55 | Murata GRM188R61C105KA93D, 1 µF 16 V X5R 0603 | — | 1 µF ≥ 10 V X5R 0603 |
| R1, R2, R7 | Yageo RC0603FR-07100KL / -0710KL / -071KL | — | 0603 1 % |
| D3 | Lite-On LTST-C191KGKT | — | any 0603 green LED |
| J2 | JST SM02B-SRSS-TB(LF)(SN) | unchanged footprint | — |
| J11, J21 | JST S3B-EH(LF)(SN) | 3 A with AWG22 | — |
| J31 | JST B3B-EH-A(LF)(SN) | 3 A with AWG22 | — |
| J1 | No part: two 0.5 mm² leads soldered into the pads | | |

The I²C/IMU/neck-cable parts (U5, C56, C57, J8, D40–D42) belong to the link side of #8 and are not covered here. Availability and prices were not checked; they have to be checked at order time.

## 5. Bench procedure

Equipment: bench supply 0–10 V / 15 A with current limit, electronic load (5 V, 0–3 A, pulse mode), oscilloscope with a 10:1 probe and a ground spring, thermocouple or thermal camera, a 2S NP-F pack (docs/battery.md), a 20 mΩ shunt or clamp meter for the battery lead.

1. **Unpowered:** check resistance VBAT_IN–GND, VBAT–GND, V5–GND (> 1 kΩ after the capacitors charge from the meter). Check each fuse is about 16 mΩ.
2. **Reverse polarity:** supply −8.4 V limited to 100 mA on J1. Expect ≤ 1 mA, nothing warm.
3. **Switch and startup:** 8.4 V, 1 A limit, switch J2 open: expect < 0.1 mA. Close J2: record V5 rise on the scope (expect about 4 ms soft start, no overshoot above 5.25 V) at 6.4 V and 8.4 V, with no load and with 2 A on V5.
4. **Buck load and ripple:** at 6.4, 7.4 and 8.4 V: V5 at 0, 0.5, 1, 2 A; switch node at U3 pin 5 (ground spring, short probe) for ringing; V5 ripple at C53 (spring ground on C53's ground pad). Expect ≤ 20 mV p-p and regulation within ± 2 %. Load step 0.2 → 1.5 A → 0.2 A (1 A/µs): over/undershoot ≤ 250 mV, settling < 200 µs.
5. **Buck temperature:** 2 A for 15 min at 8.4 V and 6.4 V, room temperature; record U3, L50, C50 temperatures. Pass: U3 case < 95 °C at 25 °C ambient (leaves margin to 40 °C ambient and to the 150 °C shutdown), no thermal shutdown. Repeat at 1 A.
6. **Servo path, current and sag:** with the pack, all 15 servos, torque on, firmware PWM Limit set: log battery-lead current and V_BAT at J1 and at each servo connector (scope, 10 kHz) during power-up, stand-up from sitting, 1 min walking, and a forced stall of one leg (hold it). Repeat with PWM Limit 100 %. Record: peak current per chain (clamp on each servo cable), sag at the connectors, whether the pack protection trips, whether V5 stays above 4.75 V and whether the head resets. This is the measurement that decides fuse rating (4 A vs 5 A) and whether 200 µF is enough.
7. **Temperatures under load:** after step 6 walking and after five stand-ups in a row: Q1, Q2, the fuses, the J11/J21 contacts, the leg cables. Pass: < 60 °C rise on any part, no discoloration.
8. **Fuse function (one sacrificial board or a fuse on a test fixture):** short a chain's VS to GND through 20 mΩ from the bench supply at 8.4 V, current limit 15 A, then from the pack: the fuse must open, the other chains and V5 must recover.
9. **Low-battery firmware:** ramp the bench supply from 8.4 V to 6.0 V while walking on a stand: the robot must sit down at the 6.8 V threshold, and must stop when the servo voltage telemetry is disconnected (unplug a data line).

## 6. Open items

- No measurement of anything above; all values in sections 2–3 are calculations or datasheet readings.
- Inductor core loss, U3's real thermal resistance on this board and the XL330 current at 8.4 V are estimates.
- Fuse rating (4 A or 5 A) and the size of the bulk capacitance depend on step 6.
- KEMET T521 values come from distributor listings; AONR21357's land pattern against the PowerDI3333-8 footprint is unchecked; Würth 74438357047's pads against the XAL4030 footprint are unchecked.
- The fab's actual copper weights and via plating need to be confirmed when ordering (section 3.1).
- The neck cable carries the 2 A logic current on two JST GH contacts (pins 1–2); GH contacts are rated 1 A each with AWG26 (*from memory, not re-checked*), so 2 A is at the limit. That is on the link side.
