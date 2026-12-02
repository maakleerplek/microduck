# MicroDuck controller

Custom electronics for a [MicroDuck](https://github.com/pollen-robotics/microduck) with an **ESP32-S3 instead of a Linux computer**: two PCBs that fit inside the original robot, for either Dynamixel XL330 or Feetech HD-1910 servos. The walking policy runs on the ESP32; a vision-language-action model on another machine steers it over Wi-Fi or BLE.

**Status: rev C design draft. Nothing has been built or measured.** Both boards pass KiCad's design rule check with no open connections and have been fitted into the CAD of both robot variants, but read the [open items](docs/design.md#7-open-items-before-ordering) before ordering anything.

| HD-1910 variant | XL330 variant (original) |
|---|---|
| ![MicroDuck with HD-1910 servos and the two boards](docs/img/robot_hd1910.png) | ![Original MicroDuck with the two boards](docs/img/robot_xl330.png) |

## The two boards

| | Head board (master) | Body board (power) |
|---|---|---|
| | ![Head board](docs/img/head_3d.png) | ![Body board](docs/img/body_3d.png) |
| Size | 65 × 30 mm, Pi Zero outline and holes | 42 × 32 mm, 1.0 mm thick |
| Where | In the head, in place of the original computer | On the battery support, between the hips |
| What | ESP32-S3, USB-C, three half-duplex servo-bus transceivers, head IMU; optional ToF, microphone, speaker amp, eye LEDs | Battery switch and protection, servo connectors on battery voltage, 5 V logic supply, torso IMU |

One locking 12-pin cable through the neck connects them. As on the original MicroDuck, the servos run straight from the 2S battery (6.4–8.4 V); for XL330 servos that is above the manufacturer's 6.0 V rating.

| Head board in the head | Body board under the trunk |
|---|---|
| ![Head board behind the face](docs/img/head_pcb_in_hd1910.png) | ![Body board on the battery support](docs/img/body_pcb_in_hd1910.png) |

The only printed part that changes is the battery support (four screw bosses and three pin pockets on its front, for the body board). The outside of the robot stays as it is.

## Contents

| Path | What |
|---|---|
| [docs/design.md](docs/design.md) | Architecture, pin maps, connector pinouts, mechanical fit, verification status, open items |
| [docs/survey.md](docs/survey.md) | Survey of the original MicroDuck and its clones |
| [docs/battery.md](docs/battery.md) | Battery options on amazon.de |
| `hardware/head`, `hardware/body` | KiCad 9 projects; `fab/` holds Gerbers, drill files, BOM, pick-and-place, STEP, schematic PDF and ERC/DRC reports |
| `hardware/gen` | Python generators that produce the KiCad files |
| [cad/](cad/README.md) | Modified battery support for both variants (STEP, 3MF) and the SolidCraft scripts that fit the boards into the robot |

## Licences

- PCB designs and documents: **CERN-OHL-P v2**.
- Scripts in `hardware/gen` and `cad/gen`: **MIT**.
- The modified battery supports in `cad/xl330` and `cad/hd1910` are derived from CAD by Pollen Robotics and by AleksWolf (kryakva) and are licensed **CC BY-NC-SA 4.0**; see [cad/README.md](cad/README.md).

Details are in [LICENSE.md](LICENSE.md).

MicroDuck is a design by Pollen Robotics. This project is independent and not endorsed by them.
