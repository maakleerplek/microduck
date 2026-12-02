# CAD: fitting the boards into the robot

All CAD work here was done with SolidCraft command scripts (`cad/gen`), driven from Python.

## What is in this folder

| Path | What |
|---|---|
| `xl330/power_support_pcb.step`, `.3mf` | Modified battery support for the original MicroDuck (Dynamixel XL330) |
| `hd1910/power_support_pcb.step`, `.3mf` | Modified battery support for the kryakva clone (Feetech HD-1910) |
| `gen/fit.py` | Places both boards in a robot variant, modifies the battery support, exports the part |
| `gen/check.py` | Collision and clearance check of the boards against the robot |
| `gen/views.py` | Renders the pictures in `docs/img` |
| `gen/mjcf_asm.py` | Turns the robot's MuJoCo model into a SolidCraft assembly of its meshes |
| `gen/slice.py` | Draws cross-sections of STL parts (used to measure the electronics bays) |

The battery support is the only printed part that changes. See section 5 of [the design notes](../docs/design.md) for what was changed and what the collision check found.

## Printing and assembly

1. Print `power_support_pcb` for your variant in place of the original `power_support`.
2. Melt four M2 heat-set inserts (Ø3.2 × 4 mm) into the bosses on its front.
3. Screw the body board to the bosses with M2 × 4 screws, components facing forward, connector for the head at the top.
4. Mount the head board on the standoffs of the original computer board, components facing the face, USB-C down. Use nylon screws for the two holes next to the antenna.
5. HD-1910 variant: trim about 1 mm off the rib of the top head shell that touches the top edge of the head board.

## Licence and sources

The two `power_support_pcb` parts are derived from other people's CAD and are licensed **CC BY-NC-SA 4.0**:

- `xl330/`: derived from the MicroDuck `power_support` by [Pollen Robotics](https://github.com/pollen-robotics/microduck_rl) (meshes CC BY-NC-SA 4.0), via the STEP conversion by [tianjin66](https://github.com/tianjin66/microduck-step-3d-models-ai-stl) (CC BY-NC-SA 4.0).
- `hd1910/`: derived from the `power_support` of [kryakva](https://github.com/AleksWolf/kryakva) by AleksWolf (CAD CC BY-NC-SA 4.0).

Changes made: two side rails, four insert bosses and three pin pockets added on the front face.

The full robot assemblies are not redistributed here. To re-run the scripts, fetch them yourself:

```text
upstream/md_src/microduck_rl                         git clone https://github.com/pollen-robotics/microduck_rl
upstream/cad_src/microduck-step-3d-models-ai-stl     git clone https://github.com/tianjin66/microduck-step-3d-models-ai-stl
upstream/cad_src/kryakva                             git clone https://github.com/AleksWolf/kryakva
```

Put them under `cad/upstream/` (or point `MICRODUCK_CAD_SRC` at the folder that holds `md_src` and `cad_src`), set `SOLIDCRAFT_CLI` to the SolidCraft command-line program, and run:

```bash
cd cad/gen && python3 fit.py hd1910
```
