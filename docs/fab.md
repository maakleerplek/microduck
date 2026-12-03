# Fabrication notes

What a board house needs to know beyond the files in `hardware/<board>/fab/`, and which DRC findings are accepted on purpose. Nothing here has been through a real fab's CAM yet.

## 1. Layer stack

Both boards have four copper layers, in this order from top to bottom:

| # | KiCad layer | Gerber file | Gerber FileFunction | Use |
|---|---|---|---|---|
| L1 | F.Cu | `*-F_Cu.gtl` | Copper,L1,Top | parts, signals, ground pour |
| L2 | In1.Cu | `*-In1_Cu.g1` | Copper,L2,Inr | ground plane |
| L3 | In2.Cu | `*-In2_Cu.g2` | Copper,L3,Inr | head: ground pour and signals; body: switched battery plane (VBAT) |
| L4 | B.Cu | `*-B_Cu.gbl` | Copper,L4,Bot | parts, signals; body: second VBAT plane |

| | Head | Body |
|---|---|---|
| Finished thickness | **1.6 mm** | **1.0 mm** (clearance to the hip servos) |
| Copper | 35 µm (1 oz) on all layers | 35 µm (1 oz) on all layers |
| Dielectric in the job file | 3 × 0.48 mm | 3 × 0.28 mm |

The dielectric thicknesses are KiCad's default even split, not a chosen stack. No impedance-controlled lines are on either board, so the fab's standard 4-layer stack for the stated finished thickness is fine; tell them the thickness, not the dielectric values. The body board's 1.0 mm is set in `body_pcb.post_route()`.

### Inner-layer numbering in the job file (issue #10)

KiCad 9.0.4 writes the inner layers into the Gerber job file (`*-job.gbrjob`) as `Copper,L5,Inr` and `Copper,L7,Inr`, while the Gerber files themselves say L2 and L3. The cause is in KiCad's job-file writer: 9.0.4 numbers inner layers as *layer id + 1*, and KiCad 9 gives In1.Cu and In2.Cu the ids 4 and 6. KiCad 9.0.5 computes *(id − B.Cu) / 2 + 1* instead (`pcbnew/exporters/gerber_jobfile_writer.cpp`, compared at tags 9.0.4 and 9.0.5). The copper artwork was never on the wrong layer; only the job file's label was wrong.

`hardware/gen/export.sh` now runs `gbrjob_check.py` after the Gerber export. It copies each copper layer's FileFunction from the Gerber header into the job file and stops the export if any declaration disagrees:

- copper files are L1…L4 exactly once, L1 = Top = F.Cu, L4 = Bot = B.Cu, and `LayerNumber` = 4;
- the copper order of the job file's `MaterialStackup` is F.Cu, In1.Cu, In2.Cu, B.Cu, and each file name matches its layer;
- both drill files span layers 1–4;
- mask, paste and legend entries name the same side as their Gerber header.

With KiCad 9.0.5 or later the copy changes nothing and only the checks run.

**Before ordering:** load the ZIP into the fab's online CAM viewer and check that it shows the layers in the order of the table above (ground plane second from the top, on the body the battery plane third). That preview is what the fab will build, whatever the metadata says.

## 2. DRC: what runs and what is accepted

All KiCad DRC checks run at their default severity, including silkscreen and library-footprint checks; the generated project files no longer switch any off. The generator makes the silkscreen clean instead of hiding the warnings:

- **References** are placed by `place_refs()` in `hardware/gen/pcbgen.py`: for each part it searches spots around (and as a last resort under) the part for a reference that clears solder-mask openings, other silkscreen, other parts' courtyards and the board edge, and that is nearer its own part than any other. It shrinks the text from 0.7 to 0.6 mm if needed, and hides a reference only when no spot is left; every footprint still carries its reference on the Fab layer, so the assembly drawings name every part. The run prints how many were placed, shrunk and hidden.
- **Library silkscreen** (outlines, pin-1 and polarity marks) is never changed. A footprint's own silk text, such as the "1" next to pin 1 of the SK6812MINI LEDs, is only moved when it collides with a neighbour, by at most 2 mm and only to spots where the same pad stays the nearest one.
- **Dangling track ends** left by the autorouter are removed after routing by `remove_dangling()` (called from `route.py`): any track segment with an unconnected end is deleted, repeatedly, so dead-end chains disappear completely. That cannot open a connection; DRC still checks for unconnected items.

Accepted exceptions, each limited to one footprint and one check:

| Board | Check | Item | Why | Where it is set |
|---|---|---|---|---|
| Head | silk_edge_clearance | J2, USB-C receptacle | Overhangs the board edge by design; its library silk marks the PCB edge line. The fab clips silk at the outline | `EDGE_SILK_WAIVERS` in pcbgen.py → `microduck_head.kicad_dru` |
| Head | silk_edge_clearance | U1, ESP32-S3-WROOM-1 | The module's antenna end sits flush with the board edge by design; its outline line lies on the edge | same |
| Head | lib_footprint_mismatch (stays a **warning**) | U1 | `module_body_courtyard()` replaces the library courtyard, which includes the antenna clearance area, with the module body, and relaxes its keep-out to copper only, so mounting holes and plastic parts may sit beside the antenna. A DRC rule cannot waive this check, so it is left visible | `head_pcb.py`, `pcbgen.module_body_courtyard()` |

The edge-silk rules apply by footprint type, so they follow the parts if placement changes. Anything else the DRC reports is a real finding to fix.

Also check by eye before ordering: open `fab/gerbers` (or the ZIP) in a Gerber viewer at board scale and look at the top and bottom silkscreen and mask layers together.
