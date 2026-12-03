# CAD: fitting the boards into the robot

All CAD work here was done with SolidCraft command scripts (`cad/gen`), driven from Python. The mechanical checks and
their results are described in [docs/mechanical.md](../docs/mechanical.md).

## What is in this folder

| Path | What |
|---|---|
| `xl330/power_support_pcb.step`, `.3mf` | Modified battery support for the original MicroDuck (Dynamixel XL330) |
| `hd1910/power_support_pcb.step`, `.3mf` | Modified battery support for the kryakva clone (Feetech HD-1910) |
| `hd1910/top_head_shell_trimmed.step`, `.3mf` | **Option, not adopted:** kryakva's top head shell with material removed on the inside around the head board's two top corners (see docs/mechanical.md, section 7). The outside is unchanged |
| `results/*.txt` | Output of the checks below, for the board files at the time of the last run |
| `gen/run_all.sh` | Runs everything below and regenerates all pictures in `docs/img` |
| `gen/fit.py` | Places both boards in a robot variant, modifies the battery support, exports the part |
| `gen/check.py` | Collision and clearance check of the boards against the robot (SolidCraft, solids) |
| `gen/plugs.py` | Mating plugs, cable bends, battery leads and solder protrusions, placed from the board files; SolidCraft clearance check of them |
| `gen/sweep.py` | Clearance of everything on the body board against the legs over the joint ranges of the robot model; rest-pose check against the meshes |
| `gen/openings.py` | Measures the trunk-base opening, the gap between the legs, the battery-lead path and the head cavity on sections |
| `gen/face.py` | Where the ToF sensor, microphone and eye LEDs sit against the face openings |
| `gen/heights.py` | Component heights from the board STEP exports against the space on each side of each board |
| `gen/head_trim.py` | HD-1910 head: board-corner clearance to the top head shell; writes the trimmed-shell option |
| `gen/geom.py`, `gen/sections.py` | Robot meshes with the leg joints set to any angle; section drawings |
| `gen/blender_inputs.sh`, `gen/blender_prep.py`, `gen/blender_render.py` | The Blender renders in `docs/img` |
| `gen/views.py` | Quick SolidCraft snapshots of the fitted robot (for checking, not published) |
| `gen/mjcf_asm.py` | Turns the robot's MuJoCo model into a SolidCraft assembly of its meshes |
| `gen/slice.py` | Draws cross-sections of STL parts |

The battery support changes in both variants; on the XL330 variant the trunk base gets a longer cable slot (`xl330/trunk_base_opening`, made by `gen/trunk_base_xl330.py`). See section 5 of [the design notes](../docs/design.md).

## Re-running the checks and pictures

After any change to the board files (`hardware/*/microduck_*.kicad_pcb` and the STEP exports in `hardware/*/fab`):

```bash
cad/gen/run_all.sh            # about 50 minutes on an M-series Mac, half of it Blender renders
cad/gen/run_all.sh --quick    # coarser joint sweep
cad/gen/run_all.sh --no-render
```

It runs, for both variants: `fit.py`, `check.py`, `plugs.py`, `blender_inputs.sh`, `openings.py`, `face.py`,
`heights.py`, `head_trim.py`, `sweep.py`, then the top-copper pictures (`hardware/gen/render.sh`, to
`docs/img/body_copper.png` and `head_copper.png`) and the Blender renders (`docs/img/render_*.jpg`). The text results
land in `cad/results`; compare them with `git diff` after a board change.

It needs:

- the SolidCraft command-line program and the upstream CAD sources (below), through `cad/gen/local.json`
  (`{"solidcraft_cli": "...", "cad_src": "..."}`) or the variables `SOLIDCRAFT_CLI` and `MICRODUCK_CAD_SRC`;
- KiCad 9 (`KICAD_CLI`, default the macOS app), `rsvg-convert`, Blender 4.1 (`BLENDER`, default the macOS app);
- Python 3 with numpy, scipy and Pillow.

Intermediate files go to `cad/build` (not in git, about 600 MB). The robot meshes are cached there
(`geom_<variant>.pkl`); delete the cache when the upstream CAD changes.

## Renders

The pictures in `docs/img` are made with Blender 4.1 (Cycles). `gen/blender_inputs.sh` writes the inputs to
`cad/build/bl`:

- `scene.json`: `gen/blender_prep.py` (part and board placements)
- `head.glb`, `body.glb`: `kicad-cli pcb export glb --subst-models --include-tracks --include-pads --include-zones --include-silkscreen --include-soldermask`
- `hd1910.obj`: the kryakva assembly tessellated by SolidCraft (`solidcraft-cli run --in kryakva.sc --out hd1910.obj`)
- `ps_xl330.stl`, `ps_hd1910.stl`: the two `power_support_pcb.step` parts exported as STL

Then `blender -b --python gen/blender_render.py -- xl330` (or `hd1910`, or `boards`). KiCad's library has no 3D
model for the USB-C socket, the two SK6812MINI LEDs, the amplifier (TQFN) and the switch connector (JST SH); they are
missing from the renders and from the checks.

## Printing and assembly

1. Print `power_support_pcb` for your variant in place of the original `power_support`.
2. Melt four M2 heat-set inserts (Ø3.2 × 4 mm) into the bosses on its front.
3. Screw the body board to the bosses with M2 × 4 screws, components facing forward, the 10-pin connector at the top. Lace the ten wires of the neck cable into a round bundle (about 4.5 mm). Lead it and the head servo cable forward between the hip links and up through the opening in the trunk base (docs/mechanical.md, section 4).
4. Mount the head board on the standoffs of the original computer board, components facing the face, USB-C down. Plug the neck cable into the connector on the back of the board before screwing it down. Use nylon screws for the two holes next to the antenna.
5. HD-1910 variant: the head board's top corners touch the inside of the top head shell in the model. Not yet decided how to clear them (docs/mechanical.md, section 7).
6. The battery leads from the contact board to the pads at the top edge of the body board have no clear path yet (docs/mechanical.md, section 5).

## Licence and sources

The `power_support_pcb` parts, the XL330 `trunk_base_opening` and the trimmed head shell are derived from other people's CAD and are licensed **CC BY-NC-SA 4.0**:

- `xl330/`: derived from the MicroDuck `power_support` and `trunk_base` by [Pollen Robotics](https://github.com/pollen-robotics/microduck_rl) (meshes CC BY-NC-SA 4.0), via the STEP conversion by [tianjin66](https://github.com/tianjin66/microduck-step-3d-models-ai-stl) (CC BY-NC-SA 4.0).
- `hd1910/`: derived from the `power_support` and `top_head_shell` of [kryakva](https://github.com/AleksWolf/kryakva) by AleksWolf (CAD CC BY-NC-SA 4.0).

Changes made: on `power_support`, four insert bosses and four pin pockets added on the front face; on the XL330 `trunk_base`, the cable slot extended from x −6 to x −10; on `top_head_shell`, two cylindrical recesses (Ø7 mm, 2.6 mm long) cut into the inside surface at the head board's top corners.

The full robot assemblies are not redistributed here. To re-run the scripts, fetch them yourself:

```text
upstream/md_src/microduck_rl                         git clone https://github.com/pollen-robotics/microduck_rl
upstream/cad_src/microduck-step-3d-models-ai-stl     git clone https://github.com/tianjin66/microduck-step-3d-models-ai-stl
upstream/cad_src/kryakva                             git clone https://github.com/AleksWolf/kryakva
```

Put them under `cad/upstream/` (or point `MICRODUCK_CAD_SRC` at the folder that holds `md_src` and `cad_src`), set `SOLIDCRAFT_CLI` to the SolidCraft command-line program, and run `cad/gen/run_all.sh`.
