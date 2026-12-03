# MicroDuck electronics survey

Survey date: 1 December 2026. Sources are the public repositories themselves (cloned and read), vendor schematics and manufacturer documentation. Items marked *not verified* could not be confirmed from a primary source.

## 1. The original MicroDuck (Pollen Robotics)

| Item | Finding |
|---|---|
| Repositories | [pollen-robotics/microduck](https://github.com/pollen-robotics/microduck) (Rust runtime, Apache-2.0), [microduck_rl](https://github.com/pollen-robotics/microduck_rl) (training + meshes; meshes are CC BY-NC-SA 4.0), [microduck_yocto](https://github.com/pollen-robotics/microduck_yocto) |
| Compute | Linux SBC **in the head**: Radxa Zero 3W (RK3566) + "Robot HAT" on prototypes; a Seeed-built RK3566 main board + power board + face board on the product version |
| Servos | 15 × Dynamixel XL330-M288-T. IDs 10–14 right leg, 20–24 left leg (hip_yaw, hip_roll, hip_pitch, knee, ankle), 30–34 head (neck_pitch, head_pitch, head_yaw, head_roll, mouth) |
| Servo bus | **One** half-duplex TTL bus, 1 Mbit/s, Dynamixel 2.0, 15 servos + the IMU node |
| Servo supply | Raw 2S pack (NP-F550, 6.6–8.2 V) straight onto the XL330 rail, i.e. above the servo's 6.0 V rating; the runtime writes Shutdown = 52, clearing the input-voltage shutdown bit, so the servos keep torque (Max Voltage Limit stays at its 7.0 V default) |
| Trunk IMU | LSM6DSV16X on an `imu_to_dxl` board that sits on the servo bus as ID 200 (gyro + SFLP quaternion read in the same sync-read as the servos) |
| Head sensors | LSM6DSV16X (I²C 0x6A, 60 Hz), ToF VL53L5CX / VL53L8CX, camera, codec + speaker + PDM mics, 12 LEDs, NFC |
| Control | 50 Hz loop, policy runs on board (ONNX Runtime). Observation = 61 floats (gyro, projected gravity, 14 joint positions, 14 velocities, 14 previous actions, 13 command values); action = 14 joint offsets. No foot contact sensors |
| Mechanics | ~800 g, ~25 cm. Head electronics bay follows the Pi Zero outline (65 × 30 mm, two stacked boards). The body holds only the battery, a passive hub and the IMU board (27 × 75 mm on the back of the battery) |
| PCB sources | Official HAT is public: [elec_RPI_Robot_HAT](https://github.com/pollen-robotics/elec_RPI_Robot_HAT) (KiCad 9, 65 × 30 mm, 4 layers). The product main/power/face board schematics are not public |

Per-servo current while walking: metal-gear joints peak at 1.6–2.5 A when unlimited; the stock firmware limits each servo to 1 A. Community builds quote 3–5 A total running current.

## 2. Clones and derivatives

| Project | Servos | Compute | IMU | Power |
|---|---|---|---|---|
| [kissqy/Microduck-kissqy](https://github.com/kissqy/Microduck-kissqy) | 15 × Feetech HD-1910 | Radxa Zero 3W | Own STM32G031 + LSM6DSV16X bus IMU | Own HAT + hub with 1000 µF |
| [fanhao375/microduck-replica](https://github.com/fanhao375/microduck-replica) | HD-1910 | Radxa Zero 3W | BNO085 (I²C) | Official HAT |
| [AleksWolf/kryakva](https://github.com/AleksWolf/kryakva) | HD-1910-C001 | Radxa Zero 3W | LSM6DSV16X module | NP-F550, passive power board, 5 V/3 A UBEC for logic |
| [LuwuDynamics/xgoduck_hardware](https://github.com/LuwuDynamics/xgoduck_hardware) | 15 × Feetech 1910 | Arduino UNO Q + driver board | *not verified* | 8.4 V 18650 pack |
| [zhuoligetu123/microduck-hd1910m](https://github.com/zhuoligetu123/microduck-hd1910m) | HD1910M | Radxa Zero 3W + USB adapter | BNO08x | 7.4–8.4 V + 5 V buck |
| [AI-FanGe/Microduck-build-tutorial](https://github.com/AI-FanGe/Microduck-build-tutorial) | 14 × XL330-M288-T | Pi Zero 2W + OpenRB-150 | BNO08x | 6 V pack |
| [jyg9/microduck-community-kit](https://github.com/jyg9/microduck-community-kit) | XL330 | (replica boards only) | GD32F303 + LSM6DSV16X bus IMU | passive hub, banana-pin battery board |
| [lachlanhurst/dukki](https://github.com/lachlanhurst/dukki) | Unitree J288 | Radxa CM4 + STM32G474 bridge | LSM6DSV16X + BMI088 | 6S, fused per segment |
| [Open Duck Mini v2](https://github.com/apirrone/Open_Duck_Mini) | Feetech STS3215 | Pi Zero 2W | BNO055 | *not verified* |

ESP32 ports (neither demonstrated walking a real robot yet):

- [xingxingRealzyx/esp-duck](https://github.com/xingxingRealzyx/esp-duck): **ESP32-S3** with 8 MB PSRAM runs the official policy in **9.6 ms per pass** (INT8 weights, FP32 activations), 50 Hz with no overruns. No servo driver; bench only.
- [cpp2go/microduck_esp32](https://github.com/cpp2go/microduck_esp32): ESP32-P4 runs the policy, ESP32-C5 is the radio; Feetech bus at 1 Mbit/s.

Remote control today is command-level only (WebRTC, BLE GATT, UDP gamepad at 30 Hz); the locomotion policy stays on the robot in every build found. Two LeRobot/ACT projects run a learned high-level policy over the walking policy, in simulation only. No published latency numbers were found.

## 3. What the existing boards teach

**Half-duplex circuit.** The Pollen HAT, the jyg9 IMU board, Waveshare's ESP32 servo driver and Seeed's XIAO bus-servo board all use an SN74LVC1G126 (TX) + SN74LVC1G125 (RX) pair at 3.3 V with a PNP transistor that derives the direction from the TX line. ROBOTIS' own reference circuit, and one community IMU board, use a single 74LVC2G241 with an explicit MCU direction pin. Every one of them pulls the bus to 3.3 V only, and Feetech buses run fine on that level in the Waveshare/Seeed designs.

**Reported failures.**

- Brown-outs are the most common complaint: whole-robot power loss while standing up, with the servo-side voltage sagging to ~3.9 V. Fixes were thicker/shorter wiring and bulk capacitance (kissqy added 1000 µF to the hub for exactly this).
- IMU fusion: the BNO085's on-chip rotation vector jumped 20–60° at footfall and caused falls; integrating the raw gyro fixed it. This favours the LSM6DSV16X with raw gyro + SFLP available side by side.
- Bus IMU boards needed interrupt-driven UART reception to hit zero missed replies at 50 Hz, a consequence of putting the IMU on the servo bus.
- Dukki rejected fast-acting fuses in favour of time-lag fuses per servo segment and added a soft-start power switch.
- Feeding a leg chain from both ends (kryakva) is the cheap answer to the 3 A rating of a single 3-pin servo connector.

## 4. Servo facts that drive the design

| | XL330-M288-T | HD-1910-C001 |
|---|---|---|
| Supply | 3.7–6.0 V (5.0 V recommended) | 4–8.4 V (Feetech spec 2026-09-07; wiki key specs say 5–8.4 V) |
| Stall | 1.47 A @ 5 V | 1.2 A @ 4.8 V |
| Bus | TTL half-duplex, "3.3 V logic, 5 V compatible", up to 4 Mbit/s | Half-duplex TTL, 38.4 k–1 Mbit/s |
| Protocol | Dynamixel 2.0 | Feetech FT-SCS packets; memory table "HLS-like, reference only" per the Feetech wiki |
| Connector | JST EH 3-pin (B3B-EH-A), 1 GND, 2 VDD, 3 DATA | "AMP2.0-3P", 1 Signal, 2 Vcc, 3 GND; signal high 2–5 V (Feetech HD-1910-C001 spec, 2026-09-07). Physical pin-1 position and mating housing still to check on a servo; see [hd1910.md](hd1910.md) |

A 5.0 V rail sits at the bottom edge of the HD-1910 range, so torque with Feetech servos at 5 V must be measured (requirement PWR-01).

No 5 V-standoff TVS clamps below 6 V (typical parts clamp at ~9 V), so a TVS cannot protect an XL330 from regenerative over-voltage; that has to come from bulk capacitance, the BEC, and monitoring.

## 5. Consequences for our two boards

1. **An ESP32-S3 can replace the Linux computer.** The policy fits in a 10 ms budget on an S3 with PSRAM, leaving half the 20 ms frame for bus I/O.
2. **The computer belongs in the head.** That is where the original and every clone put it, and it is the only place with room: the trunk is filled by the battery and the two hip servos. A first design with the ESP32 in the body needed a box on the outside of the robot and was dropped.
3. **Three buses instead of one** shortens each sync-read and lets the three UARTs run in parallel, which is what makes 50–100 Hz realistic on a microcontroller.
4. **IMU straight on I²C** (with an interrupt line) removes the bus-IMU reliability problem.
5. **Servo supply.** A regulated 5 V rail would address the brown-out reports and stop running XL330s out of spec, but three regulators made the body board larger than the original support plate. Rev C follows the original instead: battery voltage straight to the servos, with bulk capacitance on the board.
6. **Offboard VLA:** nothing in the ecosystem streams low-level control over the air, and nothing suggests it should. The sensible split is the one the official stack already uses: locomotion policy on the robot, high-level commands (velocity, head pose) over Wi-Fi/BLE.

## 6. CAD sources used

| Variant | Source | Format | Licence |
|---|---|---|---|
| XL330 (original) | [pollen-robotics/microduck_rl](https://github.com/pollen-robotics/microduck_rl) | STL meshes + MuJoCo model | CC BY-NC-SA 4.0 (meshes) |
| XL330 (original) | [tianjin66/microduck-step-3d-models-ai-stl](https://github.com/tianjin66/microduck-step-3d-models-ai-stl) | STEP reverse-engineered from the meshes | CC BY-NC-SA 4.0 |
| HD-1910 | [AleksWolf/kryakva](https://github.com/AleksWolf/kryakva) | Full STEP assembly, drawn from scratch | CC BY-NC-SA 4.0 (CAD) |

Pollen has published no STEP files, and its Onshape document is not publicly accessible. The kryakva assembly uses the same trunk coordinate frame and the same envelopes as the original (trunk base 57 × 36 mm, battery support 54.5 mm wide, head shell 92 × 123 mm), with different internal mounts. Other HD-1910 clones (kissqy, deanxizian, fanhao375) change the battery bay or the head mounts and were not checked.
